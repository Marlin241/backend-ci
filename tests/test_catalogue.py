"""Tests du catalogue (US01, US02, US07), des tickets du jour (US10) et des stats (US12)."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.dependances import utilisateur_courant
from app.horloge import maintenant
from app.main import app
from app.models import (Exemplaire, FileAttente, Livre, Role, StatutExemplaire, StatutFile,
                        Ticket, Utilisateur)


@pytest.fixture
def db():
    moteur = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(moteur)
    session = sessionmaker(bind=moteur)()
    yield session
    session.close()


@pytest.fixture
def client(db):
    agent = Utilisateur(nom="Diop", prenom="Awa", email="awa@dit.sn", mot_de_passe_hash="x",
                        numero_carte="C1", role=Role.BIBLIOTHECAIRE)
    db.add(agent)
    db.commit()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[utilisateur_courant] = lambda: agent
    yield TestClient(app)
    app.dependency_overrides.clear()


def livre_exemple(**kw):
    base = dict(titre="Une si longue lettre", auteur="Mariama Bâ", categorie="Roman")
    return Livre(**{**base, **kw})


# ---- US01 / US02 ----
def test_liste_et_recherche(client, db):
    db.add_all([livre_exemple(), livre_exemple(titre="Xala", auteur="Sembène", categorie="Roman")])
    db.commit()
    assert len(client.get("/api/livres").json()) == 2
    r = client.get("/api/livres", params={"q": "sembène"}).json()
    assert [l["titre"] for l in r] == ["Xala"]


def test_detail_livre_et_404(client, db):
    livre = livre_exemple()
    db.add(livre)
    db.commit()
    assert client.get(f"/api/livres/{livre.id}").status_code == 200
    assert client.get("/api/livres/999").status_code == 404


# ---- US07 ----
def test_ajout_livre_et_exemplaire(client):
    r = client.post("/api/admin/livres",
                    json={"titre": "Xala", "auteur": "Sembène", "categorie": "Roman"})
    assert r.status_code == 201
    r2 = client.post(f"/api/admin/livres/{r.json()['id']}/exemplaires",
                     json={"code_inventaire": "INV-001"})
    assert r2.status_code == 201
    assert r2.json()["statut"] == "DISPONIBLE"


def test_code_inventaire_unique(client, db):
    livre = livre_exemple()
    db.add(livre)
    db.commit()
    url = f"/api/admin/livres/{livre.id}/exemplaires"
    assert client.post(url, json={"code_inventaire": "A"}).status_code == 201
    assert client.post(url, json={"code_inventaire": "A"}).status_code == 409


def test_modifier_et_retirer_livre(client, db):
    livre = livre_exemple()
    db.add(livre)
    db.commit()
    r = client.patch(f"/api/admin/livres/{livre.id}", json={"categorie": "Classique"})
    assert r.json()["categorie"] == "Classique"
    assert client.delete(f"/api/admin/livres/{livre.id}").status_code == 204
    assert client.get(f"/api/livres/{livre.id}").status_code == 404


def test_retrait_refuse_si_exemplaire_emprunte(client, db):
    livre = livre_exemple()
    livre.exemplaires = [Exemplaire(code_inventaire="E1", statut=StatutExemplaire.EMPRUNTE)]
    db.add(livre)
    db.commit()
    assert client.delete(f"/api/admin/livres/{livre.id}").status_code == 409


def test_retirer_exemplaire_actif_refuse(client, db):
    livre = livre_exemple()
    exemplaire = Exemplaire(code_inventaire="E1", statut=StatutExemplaire.RESERVE)
    livre.exemplaires = [exemplaire]
    db.add(livre)
    db.commit()
    assert client.delete(f"/api/admin/exemplaires/{exemplaire.id}").status_code == 409


def test_retirer_livre_annule_sa_file(client, db):
    livre = livre_exemple()
    db.add(livre)
    db.commit()
    db.add(FileAttente(
        livre_id=livre.id,
        utilisateur_id=db.query(Utilisateur).first().id,
        position=1,
        statut=StatutFile.ACTIVE,
    ))
    db.commit()
    assert client.delete(f"/api/admin/livres/{livre.id}").status_code == 204
    db.expire_all()
    assert db.query(FileAttente).one().statut == StatutFile.ANNULEE


# ---- US10 / US12 ----
def test_tickets_du_jour_et_stats(client, db):
    livre = livre_exemple()
    livre.exemplaires = [Exemplaire(code_inventaire="E1"), Exemplaire(code_inventaire="E2")]
    db.add(livre)
    db.commit()
    etudiant = db.query(Utilisateur).first()
    db.add_all([
        Ticket(code="T-NEW", utilisateur_id=etudiant.id, exemplaire_id=livre.exemplaires[0].id,
               date_expiration=maintenant() + timedelta(hours=24)),
        Ticket(code="T-OLD", utilisateur_id=etudiant.id, exemplaire_id=livre.exemplaires[1].id,
               date_reservation=maintenant() - timedelta(days=3),
               date_expiration=maintenant() + timedelta(hours=24)),
    ])
    db.commit()
    jour = client.get("/api/admin/tickets-du-jour").json()
    assert [t["code"] for t in jour] == ["T-NEW"]
    stats = client.get("/api/stats").json()
    assert stats["livres"] == 1
    assert stats["exemplaires"] == 2
    assert stats["tickets_du_jour"] == 1
