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
