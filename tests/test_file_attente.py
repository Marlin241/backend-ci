from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.database import moteur
from app.horloge import maintenant
from app.models import (Exemplaire, FileAttente, Notification, StatutExemplaire, StatutFile,
                        StatutTicket, Ticket, Utilisateur)
from app.services import exemplaires, file_attente


def chemin(livre, moi=True):
    return f"/api/livres/{livre}/file-attente" + ("/moi" if moi else "")


def rejoindre(client, entetes, livre):
    return client.post(chemin(livre, moi=False), headers=entetes)


def reserver(client, entetes, livre):
    return client.post("/api/tickets", json={"livre_id": livre}, headers=entetes)


def mes_tickets(client, entetes):
    return client.get("/api/tickets/moi", headers=entetes).json()


@pytest.fixture
def livre_pris(client, nouvel_etudiant, nouveau_livre):
    """Un livre à un seul exemplaire, déjà réservé. Retourne (livre, détenteur, code)."""
    livre = nouveau_livre(exemplaires=1)
    detenteur = nouvel_etudiant()
    return livre, detenteur, reserver(client, detenteur, livre).json()["code"]


def annuler(client, entetes, code):
    return client.patch(f"/api/tickets/{code}/annuler", headers=entetes)


# --- Rejoindre, voir sa position, quitter -----------------------------------

def test_les_places_sont_numerotees_dans_l_ordre_d_arrivee(client, livre_pris, nouvel_etudiant):
    livre = livre_pris[0]
    premier, second = nouvel_etudiant(), nouvel_etudiant()
    reponse = rejoindre(client, premier, livre)
    assert reponse.status_code == 201
    assert reponse.json()["position"] == 1
    assert rejoindre(client, second, livre).json()["position"] == 2
    assert client.get(chemin(livre), headers=second).json()["position"] == 2


def test_quitter_fait_avancer_les_suivants(client, livre_pris, nouvel_etudiant):
    livre = livre_pris[0]
    premier, second = nouvel_etudiant(), nouvel_etudiant()
    rejoindre(client, premier, livre)
    rejoindre(client, second, livre)
    assert client.delete(chemin(livre), headers=premier).status_code == 204
    assert client.get(chemin(livre), headers=premier).status_code == 404
    assert client.get(chemin(livre), headers=second).json()["position"] == 1
    assert client.delete(chemin(livre), headers=premier).status_code == 404
    assert rejoindre(client, premier, livre).json()["position"] == 2


def test_on_ne_fait_pas_la_queue_pour_un_livre_disponible(client, etudiant, nouveau_livre):
    reponse = rejoindre(client, etudiant, nouveau_livre())
    assert reponse.status_code == 409
    assert "disponible" in reponse.json()["detail"]


def test_une_seule_place_par_livre(client, etudiant, livre_pris):
    rejoindre(client, etudiant, livre_pris[0])
    assert rejoindre(client, etudiant, livre_pris[0]).status_code == 409


def test_pas_de_place_si_on_detient_deja_le_livre(client, livre_pris):
    livre, detenteur, _ = livre_pris
    assert rejoindre(client, detenteur, livre).status_code == 409


def test_file_sur_un_livre_inconnu_ou_retire(client, etudiant, nouveau_livre):
    assert rejoindre(client, etudiant, 999999).status_code == 404
    assert rejoindre(client, etudiant, nouveau_livre(actif=False)).status_code == 404


def test_la_file_est_reservee_aux_etudiants(client, bibliothecaire, livre_pris):
    assert rejoindre(client, bibliothecaire, livre_pris[0]).status_code == 403


def test_la_reponse_donne_la_longueur_de_la_file(client, livre_pris, nouvel_etudiant):
    livre = livre_pris[0]
    premier, second = nouvel_etudiant(), nouvel_etudiant()
    assert rejoindre(client, premier, livre).json()["total"] == 1
    assert rejoindre(client, second, livre).json()["total"] == 2
    assert client.get(chemin(livre), headers=premier).json()["total"] == 2
    client.delete(chemin(livre), headers=premier)
    reponse = client.get(chemin(livre), headers=second).json()
    assert (reponse["position"], reponse["total"]) == (1, 1)


# --- Ticket automatique -----------------------------------------------------

def test_annulation_sert_le_premier_et_le_previent(client, db, livre_pris, nouvel_etudiant):
    livre, detenteur, code = livre_pris
    premier, second = nouvel_etudiant(), nouvel_etudiant()
    rejoindre(client, premier, livre)
    rejoindre(client, second, livre)

    annuler(client, detenteur, code)

    ticket = mes_tickets(client, premier)[0]
    assert ticket["statut"] == "EN_ATTENTE"
    assert ticket["livre"]["id"] == livre
    assert mes_tickets(client, second) == []
    assert client.get(chemin(livre), headers=premier).status_code == 404
    assert client.get(chemin(livre), headers=second).json()["position"] == 1
    notification = db.scalar(select(Notification))
    assert ticket["code"] in notification.message
    assert notification.lue is False
    assert db.scalar(select(Exemplaire.statut).where(Exemplaire.livre_id == livre)) == StatutExemplaire.RESERVE


def test_le_retour_au_guichet_sert_la_file(client, bibliothecaire, livre_pris, etudiant):
    livre, _, code = livre_pris
    rejoindre(client, etudiant, livre)
    client.patch(f"/api/tickets/{code}/valider", headers=bibliothecaire)
    client.patch(f"/api/tickets/{code}/retour", headers=bibliothecaire)
    assert mes_tickets(client, etudiant)[0]["livre"]["id"] == livre


def test_l_expiration_sert_la_file(client, db, livre_pris, etudiant):
    livre, _, code = livre_pris
    rejoindre(client, etudiant, livre)
    db.scalar(select(Ticket).where(Ticket.code == code)).date_expiration = maintenant() - timedelta(minutes=1)
    db.commit()
    tickets = mes_tickets(client, etudiant)
    assert [t["statut"] for t in tickets] == ["EN_ATTENTE"]


def test_un_etudiant_au_quota_est_saute_et_garde_sa_place(client, livre_pris, nouvel_etudiant, nouveau_livre):
    livre, detenteur, code = livre_pris
    complet, suivant = nouvel_etudiant(), nouvel_etudiant()
    rejoindre(client, complet, livre)
    rejoindre(client, suivant, livre)
    for _ in range(3):
        reserver(client, complet, nouveau_livre())

    annuler(client, detenteur, code)

    assert mes_tickets(client, suivant)[0]["livre"]["id"] == livre
    assert client.get(chemin(livre), headers=complet).json()["position"] == 1


def test_un_compte_desactive_n_est_pas_servi(client, db, livre_pris, etudiant):
    livre, detenteur, code = livre_pris
    rejoindre(client, etudiant, livre)
    db.scalar(select(Utilisateur).where(Utilisateur.email == "etudiant@biblioticket.sn")).actif = False
    db.commit()
    annuler(client, detenteur, code)
    db.expire_all()
    assert db.scalar(select(Exemplaire.statut).where(Exemplaire.livre_id == livre)) == StatutExemplaire.DISPONIBLE


def test_reserver_directement_ferme_sa_place_dans_la_file(client, db, livre_pris, etudiant, nouveau_livre):
    livre, detenteur, code = livre_pris
    rejoindre(client, etudiant, livre)
    autres = [reserver(client, etudiant, nouveau_livre()).json()["code"] for _ in range(3)]
    annuler(client, detenteur, code)          # sauté : quota atteint
    annuler(client, etudiant, autres[0])
    assert reserver(client, etudiant, livre).status_code == 201
    assert client.get(chemin(livre), headers=etudiant).status_code == 404


# --- Outils pour la gestion du catalogue (US07) -----------------------------

def test_un_nouvel_exemplaire_sert_la_file(client, db, livre_pris, etudiant):
    livre = livre_pris[0]
    rejoindre(client, etudiant, livre)
    nouveau = Exemplaire(livre_id=livre, code_inventaire="NOUVEAU-1")
    db.add(nouveau)
    exemplaires.liberer(db, nouveau)
    db.commit()
    assert mes_tickets(client, etudiant)[0]["code_inventaire"] == "NOUVEAU-1"


def test_retirer_un_livre_annule_sa_file(client, db, livre_pris, etudiant):
    livre = livre_pris[0]
    rejoindre(client, etudiant, livre)
    file_attente.annuler_pour_livre(db, livre)
    db.commit()
    assert db.scalar(select(FileAttente.statut)) == StatutFile.ANNULEE


# --- Accès simultanés (PostgreSQL seulement) --------------------------------

@pytest.mark.skipif(moteur.dialect.name != "postgresql", reason="verrous PostgreSQL")
def test_deux_retours_simultanes_servent_deux_etudiants(client, db, nouvel_etudiant, nouveau_livre):
    livre = nouveau_livre(exemplaires=4)
    detenteurs = [nouvel_etudiant() for _ in range(4)]
    codes = [reserver(client, e, livre).json()["code"] for e in detenteurs]
    attente = [nouvel_etudiant() for _ in range(4)]
    for e in attente:
        rejoindre(client, e, livre)
    with ThreadPoolExecutor(4) as executeur:
        reponses = list(executeur.map(lambda d: annuler(client, *d), zip(detenteurs, codes)))
    assert [r.status_code for r in reponses] == [200] * 4
    assert [len(mes_tickets(client, e)) for e in attente] == [1] * 4
    actifs = db.scalars(select(Ticket).where(Ticket.statut == StatutTicket.EN_ATTENTE)).all()
    assert len({t.exemplaire_id for t in actifs}) == 4
