"""Cas limites de la gestion du catalogue et de la liste des tickets (US07, US10)."""
from concurrent.futures import ThreadPoolExecutor, wait

import pytest
from sqlalchemy import select

from app.database import SessionLocale, moteur
from app.horloge import maintenant
from app.models import Exemplaire, Livre, StatutExemplaire, Utilisateur
from app.services import emission
from app.services.tickets import verrouiller_exemplaire
from tests.test_tickets import faire_expirer, reserver

postgres_seul = pytest.mark.skipif(
    moteur.dialect.name != "postgresql", reason="les verrous de ligne exigent PostgreSQL"
)


def exemplaire_de(db, livre_id):
    return db.scalar(select(Exemplaire.id).where(Exemplaire.livre_id == livre_id))


def retirer_exemplaire(client, entetes, identifiant):
    return client.patch(f"/api/exemplaires/{identifiant}", json={"retirer": True}, headers=entetes)


def retirer_livre(client, entetes, livre_id):
    return client.delete(f"/api/livres/{livre_id}", headers=entetes)


def test_sans_date_tous_les_tickets_sont_listes(client, db, etudiant, bibliothecaire, nouveau_livre):
    code = reserver(client, etudiant, nouveau_livre()).json()["code"]
    reponse = client.get("/api/tickets", headers=bibliothecaire)
    assert reponse.status_code == 200
    assert [t["code"] for t in reponse.json()] == [code]


def test_un_ticket_echu_ne_bloque_pas_le_retrait_d_un_exemplaire(
        client, db, etudiant, bibliothecaire, nouveau_livre):
    livre = nouveau_livre()
    faire_expirer(db, reserver(client, etudiant, livre).json()["code"])
    reponse = retirer_exemplaire(client, bibliothecaire, exemplaire_de(db, livre))
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "INDISPONIBLE"


def test_un_ticket_echu_ne_bloque_pas_le_retrait_d_un_livre(
        client, db, etudiant, bibliothecaire, nouveau_livre):
    livre = nouveau_livre()
    faire_expirer(db, reserver(client, etudiant, livre).json()["code"])
    assert retirer_livre(client, bibliothecaire, livre).status_code == 204


@pytest.mark.parametrize("champ", ["titre", "auteur", "categorie"])
def test_un_champ_obligatoire_ne_peut_pas_etre_vide(client, bibliothecaire, nouveau_livre, champ):
    reponse = client.put(f"/api/livres/{nouveau_livre()}", json={champ: None}, headers=bibliothecaire)
    assert reponse.status_code == 400
    assert champ in reponse.json()["detail"]


def test_un_champ_facultatif_peut_etre_efface(client, bibliothecaire, nouveau_livre):
    reponse = client.put(f"/api/livres/{nouveau_livre()}", json={"editeur": None},
                         headers=bibliothecaire)
    assert reponse.status_code == 200


@postgres_seul
@pytest.mark.parametrize("cible", ["exemplaire", "livre"])
def test_un_retrait_attend_la_reservation_en_cours(client, db, bibliothecaire, nouveau_livre, cible):
    livre = nouveau_livre()
    identifiant = exemplaire_de(db, livre)
    etudiant = db.scalar(select(Utilisateur.id).where(Utilisateur.email == "etudiant@biblioticket.sn"))
    db.commit()
    with ThreadPoolExecutor(1) as executeur:
        with SessionLocale() as reservation:
            emission.creer_ticket(reservation, etudiant,
                                  verrouiller_exemplaire(reservation, identifiant))
            if cible == "exemplaire":
                retrait = executeur.submit(retirer_exemplaire, client, bibliothecaire, identifiant)
            else:
                retrait = executeur.submit(retirer_livre, client, bibliothecaire, livre)
            wait([retrait], timeout=2)  # le temps que le retrait atteigne l'exemplaire verrouillé
            reservation.commit()
        assert retrait.result(timeout=10).status_code == 409
    db.expire_all()
    assert db.get(Exemplaire, identifiant).statut == StatutExemplaire.RESERVE
    assert db.get(Livre, livre).actif
