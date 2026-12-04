import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.database import moteur
from app.horloge import maintenant
from app.models import Exemplaire, Parametre, StatutExemplaire, Ticket


def reserver(client, entetes, livre_id):
    return client.post("/api/tickets", json={"livre_id": livre_id}, headers=entetes)


def statuts_exemplaires(db, livre_id):
    db.expire_all()
    requete = select(Exemplaire.statut).where(Exemplaire.livre_id == livre_id).order_by(Exemplaire.id)
    return list(db.scalars(requete))


def faire_expirer(db, code):
    db.scalar(select(Ticket).where(Ticket.code == code)).date_expiration = maintenant() - timedelta(minutes=1)
    db.commit()


def date(texte):
    return datetime.fromisoformat(texte)


# --- Réservation (US03) -----------------------------------------------------

def test_reserver_cree_un_ticket_et_bloque_un_exemplaire(client, db, etudiant, nouveau_livre):
    livre = nouveau_livre(exemplaires=2)
    reponse = reserver(client, etudiant, livre)
    assert reponse.status_code == 201
    ticket = reponse.json()
    assert re.fullmatch(r"BIB-\d{4}-[2-9A-HJ-NP-TV-Z]{6}", ticket["code"])
    assert ticket["statut"] == "EN_ATTENTE"
    assert ticket["livre"]["id"] == livre
    assert ticket["etudiant"]["numero_carte"] == "DIT-0001"
    assert date(ticket["date_expiration"]) - date(ticket["date_reservation"]) == timedelta(hours=48)
    assert date(ticket["date_reservation"]).utcoffset() == timedelta(0)
    assert statuts_exemplaires(db, livre) == [StatutExemplaire.RESERVE, StatutExemplaire.DISPONIBLE]


def test_reserver_sans_exemplaire_libre(client, etudiant, nouvel_etudiant, nouveau_livre):
    livre = nouveau_livre(exemplaires=1)
    reserver(client, etudiant, livre)
    reponse = reserver(client, nouvel_etudiant(), livre)
    assert reponse.status_code == 409
    assert "exemplaire" in reponse.json()["detail"]


@pytest.mark.parametrize("actif", [False, None])
def test_reserver_un_livre_absent_ou_retire(client, etudiant, nouveau_livre, actif):
    livre = nouveau_livre(actif=False) if actif is False else 999999
    assert reserver(client, etudiant, livre).status_code == 404


def test_reserver_est_reserve_aux_etudiants(client, bibliothecaire, nouveau_livre):
    livre = nouveau_livre()
    assert reserver(client, bibliothecaire, livre).status_code == 403
    assert client.post("/api/tickets", json={"livre_id": livre}).status_code == 401


# --- Quota ------------------------------------------------------------------

def test_un_seul_ticket_actif_par_livre(client, etudiant, nouveau_livre):
    livre = nouveau_livre(exemplaires=2)
    reserver(client, etudiant, livre)
    reponse = reserver(client, etudiant, livre)
    assert reponse.status_code == 409
    assert "déjà" in reponse.json()["detail"]


def test_quota_de_trois_tickets_actifs_retraits_compris(client, etudiant, bibliothecaire, nouveau_livre):
    premier = reserver(client, etudiant, nouveau_livre()).json()["code"]
    client.patch(f"/api/tickets/{premier}/valider", headers=bibliothecaire)
    reserver(client, etudiant, nouveau_livre())
    reserver(client, etudiant, nouveau_livre())
    quatrieme = nouveau_livre()
    reponse = reserver(client, etudiant, quatrieme)
    assert reponse.status_code == 409
    assert "Quota" in reponse.json()["detail"]
    client.patch(f"/api/tickets/{premier}/retour", headers=bibliothecaire)
    assert reserver(client, etudiant, quatrieme).status_code == 201


def test_les_parametres_sont_appliques(client, db, etudiant, nouveau_livre):
    db.get(Parametre, "quota_tickets").valeur = 1
    db.get(Parametre, "duree_validite_h").valeur = 24
    db.commit()
    ticket = reserver(client, etudiant, nouveau_livre()).json()
    assert date(ticket["date_expiration"]) - date(ticket["date_reservation"]) == timedelta(hours=24)
    assert reserver(client, etudiant, nouveau_livre()).status_code == 409


# --- Consultation (US04) ----------------------------------------------------

def test_mes_tickets_du_plus_recent_au_plus_ancien(client, etudiant, nouvel_etudiant, nouveau_livre):
    codes = [reserver(client, etudiant, nouveau_livre()).json()["code"] for _ in range(2)]
    reserver(client, nouvel_etudiant(), nouveau_livre())
    reponse = client.get("/api/tickets/moi", headers=etudiant)
    assert [t["code"] for t in reponse.json()] == codes[::-1]


def test_liste_des_tickets_du_jour_est_reservee_au_personnel(client, etudiant, bibliothecaire):
    chemin = "/api/tickets?date=2026-12-04"
    assert client.get(chemin, headers=bibliothecaire).status_code == 200
    assert client.get(chemin, headers=etudiant).status_code == 403
    assert client.get(chemin).status_code == 401


def test_consulter_un_ticket(client, etudiant, bibliothecaire, nouvel_etudiant, nouveau_livre):
    code = reserver(client, etudiant, nouveau_livre()).json()["code"]
    assert client.get(f"/api/tickets/{code}", headers=etudiant).status_code == 200
    assert client.get(f"/api/tickets/{code.lower()}", headers=bibliothecaire).json()["code"] == code
    assert client.get(f"/api/tickets/{code}", headers=nouvel_etudiant()).status_code == 404
    assert client.get("/api/tickets/BIB-2026-ZZZZZZ", headers=bibliothecaire).status_code == 404


# --- Annulation (US05) ------------------------------------------------------

def test_annuler_libere_l_exemplaire(client, db, etudiant, nouveau_livre):
    livre = nouveau_livre()
    code = reserver(client, etudiant, livre).json()["code"]
    reponse = client.patch(f"/api/tickets/{code}/annuler", headers=etudiant)
    assert reponse.json()["statut"] == "ANNULE"
    assert statuts_exemplaires(db, livre) == [StatutExemplaire.DISPONIBLE]
    assert client.patch(f"/api/tickets/{code}/annuler", headers=etudiant).status_code == 409


def test_on_n_annule_pas_le_ticket_d_un_autre(client, etudiant, nouvel_etudiant, nouveau_livre):
    code = reserver(client, etudiant, nouveau_livre()).json()["code"]
    assert client.patch(f"/api/tickets/{code}/annuler", headers=nouvel_etudiant()).status_code == 404


# --- Retrait et retour (US06, US08) -----------------------------------------

def test_valider_puis_enregistrer_le_retour(client, db, etudiant, bibliothecaire, nouveau_livre):
    livre = nouveau_livre()
    code = reserver(client, etudiant, livre).json()["code"]

    retrait = client.patch(f"/api/tickets/{code}/valider", headers=bibliothecaire).json()
    assert retrait["statut"] == "RETIRE"
    assert date(retrait["date_retour_prevue"]) - date(retrait["date_retrait"]) == timedelta(days=14)
    assert statuts_exemplaires(db, livre) == [StatutExemplaire.EMPRUNTE]
    assert client.patch(f"/api/tickets/{code}/annuler", headers=etudiant).status_code == 409

    retour = client.patch(f"/api/tickets/{code}/retour", headers=bibliothecaire).json()
    assert retour["statut"] == "RENDU"
    assert retour["date_retour"]
    assert statuts_exemplaires(db, livre) == [StatutExemplaire.DISPONIBLE]


def test_transitions_interdites(client, etudiant, bibliothecaire, nouveau_livre):
    code = reserver(client, etudiant, nouveau_livre()).json()["code"]
    assert client.patch(f"/api/tickets/{code}/retour", headers=bibliothecaire).status_code == 409
    client.patch(f"/api/tickets/{code}/valider", headers=bibliothecaire)
    assert client.patch(f"/api/tickets/{code}/valider", headers=bibliothecaire).status_code == 409


@pytest.mark.parametrize("action", ["valider", "retour"])
def test_le_guichet_est_reserve_au_bibliothecaire(client, etudiant, nouveau_livre, action):
    code = reserver(client, etudiant, nouveau_livre()).json()["code"]
    assert client.patch(f"/api/tickets/{code}/{action}", headers=etudiant).status_code == 403


# --- Expiration -------------------------------------------------------------

def test_un_ticket_echu_expire_a_la_consultation(client, db, etudiant, nouveau_livre):
    livre = nouveau_livre()
    code = reserver(client, etudiant, livre).json()["code"]
    faire_expirer(db, code)
    assert client.get("/api/tickets/moi", headers=etudiant).json()[0]["statut"] == "EXPIRE"
    assert statuts_exemplaires(db, livre) == [StatutExemplaire.DISPONIBLE]


def test_un_ticket_echu_ne_peut_plus_etre_valide(client, db, etudiant, bibliothecaire, nouveau_livre):
    code = reserver(client, etudiant, nouveau_livre()).json()["code"]
    faire_expirer(db, code)
    reponse = client.patch(f"/api/tickets/{code}/valider", headers=bibliothecaire)
    assert reponse.status_code == 409
    assert "expiré" in reponse.json()["detail"]


def test_l_expiration_libere_l_exemplaire_pour_un_autre(client, db, etudiant, nouvel_etudiant, nouveau_livre):
    livre = nouveau_livre()
    faire_expirer(db, reserver(client, etudiant, livre).json()["code"])
    assert reserver(client, nouvel_etudiant(), livre).status_code == 201


def test_un_livre_emprunte_n_expire_pas(client, db, etudiant, bibliothecaire, nouveau_livre):
    code = reserver(client, etudiant, nouveau_livre()).json()["code"]
    client.patch(f"/api/tickets/{code}/valider", headers=bibliothecaire)
    faire_expirer(db, code)
    assert client.get(f"/api/tickets/{code}", headers=etudiant).json()["statut"] == "RETIRE"


# --- Accès simultanés (PostgreSQL seulement) --------------------------------

postgres_seul = pytest.mark.skipif(moteur.dialect.name != "postgresql", reason="verrous PostgreSQL")


@postgres_seul
def test_deux_etudiants_n_obtiennent_pas_le_meme_exemplaire(client, db, nouvel_etudiant, nouveau_livre):
    livre = nouveau_livre(exemplaires=1)
    etudiants = [nouvel_etudiant() for _ in range(8)]
    with ThreadPoolExecutor(8) as executeur:
        codes = sorted(r.status_code for r in executeur.map(lambda e: reserver(client, e, livre), etudiants))
    assert codes == [201] + [409] * 7
    assert len(list(db.scalars(select(Ticket)))) == 1


@postgres_seul
def test_le_quota_resiste_aux_requetes_simultanees(client, db, etudiant, nouveau_livre):
    livres = [nouveau_livre() for _ in range(8)]
    with ThreadPoolExecutor(8) as executeur:
        codes = sorted(r.status_code for r in executeur.map(lambda l: reserver(client, etudiant, l), livres))
    assert codes == [201] * 3 + [409] * 5
