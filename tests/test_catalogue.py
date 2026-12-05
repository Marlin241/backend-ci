"""Tests du catalogue (US01, US02, US07), des tickets du jour (US10) et des stats (US12)."""
from datetime import datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.dependances import utilisateur_courant
from app.horloge import maintenant
from app.main import app
from app.models import (
    Exemplaire,
    FileAttente,
    Livre,
    Role,
    StatutExemplaire,
    StatutFile,
    StatutTicket,
    Ticket,
    Utilisateur,
)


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
    disponible = livre_exemple(isbn="978-2-000-00001-1")
    disponible.exemplaires = [Exemplaire(code_inventaire="A-1")]
    indisponible = livre_exemple(
        titre="Xala", auteur="Sembène", categorie="Essai", isbn="978-2-000-00002-8"
    )
    indisponible.exemplaires = [
        Exemplaire(code_inventaire="X-1", statut=StatutExemplaire.EMPRUNTE)
    ]
    db.add_all([disponible, indisponible])
    db.commit()
    livres = client.get("/api/livres").json()
    assert len(livres) == 2
    assert {livre["exemplaires_disponibles"] for livre in livres} == {0, 1}
    disponibles = client.get("/api/livres", params={"disponible": True}).json()
    assert [livre["titre"] for livre in disponibles] == ["Une si longue lettre"]
    assert client.get("/api/livres", params={"disponible": False}).json()[0]["titre"] == "Xala"
    assert [livre["titre"] for livre in client.get(
        "/api/livres", params={"categorie": "Roman"}
    ).json()] == ["Une si longue lettre"]
    assert [livre["titre"] for livre in client.get(
        "/api/livres", params={"q": "longue"}
    ).json()] == ["Une si longue lettre"]
    assert [livre["titre"] for livre in client.get(
        "/api/livres", params={"q": "sembène"}
    ).json()] == ["Xala"]
    assert [livre["titre"] for livre in client.get(
        "/api/livres", params={"q": "978-2-000-00002"}
    ).json()] == ["Xala"]
    combine = client.get(
        "/api/livres",
        params={"q": "978-2-000-00001", "categorie": "Roman", "disponible": True},
    ).json()
    assert [livre["titre"] for livre in combine] == ["Une si longue lettre"]


def test_detail_livre_et_404(client, db):
    livre = livre_exemple(
        isbn="978-2-000-00003-5",
        editeur="Présence Africaine",
        annee=1979,
        description="Roman sénégalais",
        image_url="https://example.com/livre.jpg",
    )
    livre.exemplaires = [
        Exemplaire(code_inventaire="D-1"),
        Exemplaire(code_inventaire="D-2", statut=StatutExemplaire.EMPRUNTE),
    ]
    db.add(livre)
    db.commit()
    detail = client.get(f"/api/livres/{livre.id}")
    assert detail.status_code == 200
    livre_json = detail.json()
    assert livre_json["titre"] == livre.titre
    assert livre_json["auteur"] == livre.auteur
    assert livre_json["categorie"] == livre.categorie
    assert livre_json["editeur"] == livre.editeur
    assert livre_json["annee"] == livre.annee
    assert livre_json["isbn"] == livre.isbn
    assert livre_json["description"] == livre.description
    assert livre_json["image_url"] == livre.image_url
    assert livre_json["exemplaires_disponibles"] == 1
    assert {exemplaire["code_inventaire"] for exemplaire in livre_json["exemplaires"]} == {
        "D-1", "D-2"
    }
    assert client.get("/api/livres/999").status_code == 404


# ---- US07 ----
def test_ajout_livre_et_exemplaire(client):
    r = client.post("/api/livres",
                    json={"titre": "Xala", "auteur": "Sembène", "categorie": "Roman"})
    assert r.status_code == 201
    r2 = client.post(f"/api/livres/{r.json()['id']}/exemplaires",
                     json={"code_inventaire": "INV-001"})
    assert r2.status_code == 201
    assert r2.json()["statut"] == "DISPONIBLE"


def test_code_inventaire_unique(client, db):
    livre = livre_exemple()
    db.add(livre)
    db.commit()
    url = f"/api/livres/{livre.id}/exemplaires"
    assert client.post(url, json={"code_inventaire": "A"}).status_code == 201
    assert client.post(url, json={"code_inventaire": "A"}).status_code == 409


def test_modifier_et_retirer_livre(client, db):
    livre = livre_exemple()
    db.add(livre)
    db.commit()
    r = client.put(f"/api/livres/{livre.id}", json={"categorie": "Classique"})
    assert r.json()["categorie"] == "Classique"
    assert client.delete(f"/api/livres/{livre.id}").status_code == 204
    assert client.get(f"/api/livres/{livre.id}").status_code == 404


def test_retrait_refuse_si_exemplaire_emprunte(client, db):
    livre = livre_exemple()
    livre.exemplaires = [Exemplaire(code_inventaire="E1", statut=StatutExemplaire.EMPRUNTE)]
    db.add(livre)
    db.commit()
    assert client.delete(f"/api/livres/{livre.id}").status_code == 409


def test_retirer_exemplaire_actif_refuse(client, db):
    livre = livre_exemple()
    exemplaire = Exemplaire(code_inventaire="E1", statut=StatutExemplaire.RESERVE)
    livre.exemplaires = [exemplaire]
    db.add(livre)
    db.commit()
    assert client.patch(
        f"/api/exemplaires/{exemplaire.id}", json={"retirer": True}
    ).status_code == 409


def test_modifier_et_retirer_exemplaire(client, db):
    livre = livre_exemple()
    exemplaire = Exemplaire(code_inventaire="E1")
    livre.exemplaires = [exemplaire]
    db.add(livre)
    db.commit()
    modification = client.patch(
        f"/api/exemplaires/{exemplaire.id}", json={"code_inventaire": "E2"}
    )
    assert modification.json()["code_inventaire"] == "E2"
    retrait = client.patch(
        f"/api/exemplaires/{exemplaire.id}", json={"retirer": True}
    )
    assert retrait.json()["statut"] == "INDISPONIBLE"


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
    assert client.delete(f"/api/livres/{livre.id}").status_code == 204
    db.expire_all()
    assert db.query(FileAttente).one().statut == StatutFile.ANNULEE


# ---- US10 / US12 ----
def test_tickets_par_date_et_stats_admin(client, db):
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
               date_expiration=maintenant() + timedelta(hours=24),
               statut=StatutTicket.RENDU),
    ])
    db.commit()
    jour = client.get(
        "/api/tickets", params={"date": maintenant().date().isoformat()}
    ).json()
    assert [t["code"] for t in jour] == ["T-NEW"]
    assert len(client.get("/api/tickets").json()) == 2
    assert client.get("/api/stats").status_code == 403

    administrateur = Utilisateur(
        nom="Admin",
        prenom="Test",
        email="admin@dit.sn",
        mot_de_passe_hash="x",
        numero_carte="A1",
        role=Role.ADMIN,
    )
    db.add(administrateur)
    db.commit()
    app.dependency_overrides[utilisateur_courant] = lambda: administrateur
    stats = client.get("/api/stats").json()
    assert stats["livres"] == 1
    assert stats["exemplaires"] == 2
    assert stats["reservations"] == 2
    assert stats["taux_retrait"] == 50
    assert stats["livres_plus_demandes"] == [
        {
            "livre_id": livre.id,
            "titre": livre.titre,
            "auteur": livre.auteur,
            "reservations": 2,
        }
    ]


def test_tickets_du_jour_inclut_les_bornes_utc_et_trie_du_plus_recent(client, db):
    debut = datetime.combine(maintenant().date(), time.min)
    livre = livre_exemple()
    livre.exemplaires = [
        Exemplaire(code_inventaire=f"J-{index}") for index in range(5)
    ]
    db.add(livre)
    db.commit()
    etudiant = db.query(Utilisateur).first()
    reservations = [
        ("AVANT", debut - timedelta(microseconds=1)),
        ("DEBUT", debut),
        ("MIDI", debut + timedelta(hours=12)),
        ("FIN", debut + timedelta(days=1) - timedelta(microseconds=1)),
        ("APRES", debut + timedelta(days=1)),
    ]
    db.add_all([
        Ticket(
            code=code,
            utilisateur_id=etudiant.id,
            exemplaire_id=exemplaire.id,
            date_reservation=date_reservation,
            date_expiration=date_reservation + timedelta(days=2),
        )
        for (code, date_reservation), exemplaire in zip(reservations, livre.exemplaires)
    ])
    db.commit()

    reponse = client.get("/api/tickets", params={"date": debut.date().isoformat()})

    assert reponse.status_code == 200
    tickets = reponse.json()
    assert [ticket["code"] for ticket in tickets] == ["FIN", "MIDI", "DEBUT"]
    assert tickets[0]["livre"]["titre"] == "Une si longue lettre"
    assert tickets[0]["code_inventaire"] == "J-3"
    assert tickets[0]["etudiant"]["numero_carte"] == "C1"
