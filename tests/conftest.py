import os
import tempfile

# Base de test : PostgreSQL en CI (TEST_DATABASE_URL), sinon un fichier SQLite jetable.
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or (
    f"sqlite:///{tempfile.mkdtemp()}/test.db"
)
os.environ["SEED_PASSWORD_ADMIN"] = "admin-test-123"
os.environ["SEED_PASSWORD_BIBLIOTHECAIRE"] = "biblio-test-123"
os.environ["SEED_PASSWORD_ETUDIANT"] = "etudiant-test-123"

import pytest
from fastapi.testclient import TestClient

from app import initialisation
from app.database import Base, SessionLocale, moteur
from app.main import app
from app.models import Exemplaire, Livre


@pytest.fixture
def client():
    """API sur une base neuve, avec les données initiales."""
    Base.metadata.drop_all(moteur)
    initialisation._faite = False
    with TestClient(app) as client:
        yield client


@pytest.fixture
def db(client):
    with SessionLocale() as session:
        yield session


def se_connecter(client, email, mot_de_passe) -> dict:
    """En-têtes d'une requête authentifiée."""
    reponse = client.post("/api/auth/login", json={"email": email, "mot_de_passe": mot_de_passe})
    return {"Authorization": f"Bearer {reponse.json()['access_token']}"}


@pytest.fixture
def etudiant(client):
    return se_connecter(client, "etudiant@biblioticket.sn", "etudiant-test-123")


@pytest.fixture
def bibliothecaire(client):
    return se_connecter(client, "bibliothecaire@biblioticket.sn", "biblio-test-123")


@pytest.fixture
def nouvel_etudiant(client):
    """Fabrique d'étudiants supplémentaires."""
    numeros = iter(range(100, 200))

    def creer():
        n = next(numeros)
        compte = {"nom": "Ba", "prenom": f"Étudiant{n}", "email": f"e{n}@dit.sn",
                  "mot_de_passe": "mot-de-passe-test", "numero_carte": f"DIT-{n}"}
        client.post("/api/auth/register", json=compte)
        return se_connecter(client, compte["email"], compte["mot_de_passe"])

    return creer


@pytest.fixture
def nouveau_livre(db):
    """Fabrique de livres avec leurs exemplaires ; retourne l'identifiant."""
    numeros = iter(range(1, 100))

    def creer(exemplaires=1, actif=True):
        n = next(numeros)
        livre = Livre(titre=f"Livre d'essai {n}", auteur="Auteur", categorie="Test", actif=actif)
        livre.exemplaires = [Exemplaire(code_inventaire=f"T-{n}-{i}") for i in range(exemplaires)]
        db.add(livre)
        db.commit()
        return livre.id

    return creer
