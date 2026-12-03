from datetime import timedelta

import pytest
from sqlalchemy import select

from app.horloge import maintenant
from app.models import Ticket


@pytest.fixture
def tour_arrive(client, etudiant, nouvel_etudiant, nouveau_livre):
    """L'étudiant de test attend un livre, qui vient de se libérer."""
    livre = nouveau_livre()
    detenteur = nouvel_etudiant()
    code = client.post("/api/tickets", json={"livre_id": livre}, headers=detenteur).json()["code"]
    client.post(f"/api/livres/{livre}/file-attente", headers=etudiant)
    client.patch(f"/api/tickets/{code}/annuler", headers=detenteur)
    return detenteur


def test_lister_mes_notifications(client, etudiant, tour_arrive):
    liste = client.get("/api/notifications", headers=etudiant).json()
    assert len(liste) == 1
    code = client.get("/api/tickets/moi", headers=etudiant).json()[0]["code"]
    assert liste[0]["ticket_code"] == code
    assert liste[0]["lue"] is False
    assert liste[0]["date_creation"].endswith("Z")
    assert client.get("/api/notifications", headers=tour_arrive).json() == []


def test_marquer_comme_lue(client, etudiant, tour_arrive):
    numero = client.get("/api/notifications", headers=etudiant).json()[0]["id"]
    assert client.patch(f"/api/notifications/{numero}/lue", headers=etudiant).json()["lue"] is True
    assert client.patch(f"/api/notifications/{numero}/lue", headers=etudiant).status_code == 200
    assert client.get("/api/notifications", headers=etudiant).json()[0]["lue"] is True


def test_on_ne_touche_pas_aux_notifications_des_autres(client, etudiant, tour_arrive):
    numero = client.get("/api/notifications", headers=etudiant).json()[0]["id"]
    assert client.patch(f"/api/notifications/{numero}/lue", headers=tour_arrive).status_code == 404
    assert client.patch("/api/notifications/999999/lue", headers=etudiant).status_code == 404


def test_consulter_ses_notifications_applique_les_expirations(client, db, etudiant, nouvel_etudiant, nouveau_livre):
    livre = nouveau_livre()
    code = client.post("/api/tickets", json={"livre_id": livre}, headers=nouvel_etudiant()).json()["code"]
    client.post(f"/api/livres/{livre}/file-attente", headers=etudiant)
    db.scalar(select(Ticket).where(Ticket.code == code)).date_expiration = maintenant() - timedelta(minutes=1)
    db.commit()
    assert len(client.get("/api/notifications", headers=etudiant).json()) == 1


def test_reservees_aux_etudiants(client, bibliothecaire):
    assert client.get("/api/notifications", headers=bibliothecaire).status_code == 403
    assert client.get("/api/notifications").status_code == 401
