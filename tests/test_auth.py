from datetime import timedelta

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import JWT_SECRET
from app.horloge import maintenant
from app.models import Role, Utilisateur
from app.dependances import exiger_role

INSCRIPTION = {
    "nom": "Sarr", "prenom": "Khady", "email": "Khady.Sarr@dit.sn",
    "mot_de_passe": "un-bon-mot-de-passe", "numero_carte": "DIT-0042",
}
ETUDIANT = {"email": "etudiant@biblioticket.sn", "mot_de_passe": "etudiant-test-123"}
BIBLIOTHECAIRE = {"email": "bibliothecaire@biblioticket.sn", "mot_de_passe": "biblio-test-123"}


def entetes(client, compte):
    jeton = client.post("/api/auth/login", json=compte).json()["access_token"]
    return {"Authorization": f"Bearer {jeton}"}


def test_inscription_cree_un_etudiant_sans_exposer_le_mot_de_passe(client):
    reponse = client.post("/api/auth/register", json=INSCRIPTION)
    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["role"] == "ETUDIANT"
    assert corps["email"] == "khady.sarr@dit.sn"
    assert not any("mot_de_passe" in cle for cle in corps)


def test_inscription_ignore_un_role_demande(client):
    reponse = client.post("/api/auth/register", json={**INSCRIPTION, "role": "ADMIN"})
    assert reponse.json()["role"] == "ETUDIANT"


@pytest.mark.parametrize("doublon, message", [
    ({"numero_carte": "DIT-9999"}, "e-mail"),
    ({"email": "autre@dit.sn"}, "carte"),
])
def test_inscription_refuse_les_doublons(client, doublon, message):
    client.post("/api/auth/register", json=INSCRIPTION)
    reponse = client.post("/api/auth/register", json={**INSCRIPTION, **doublon})
    assert reponse.status_code == 409
    assert message in reponse.json()["detail"]


@pytest.mark.parametrize("champ, valeur", [
    ("email", "pas-un-email"),
    ("mot_de_passe", "court"),
    ("mot_de_passe", "é" * 40),  # plus de 72 octets : limite de bcrypt
    ("numero_carte", "   "),
    ("nom", ""),
])
def test_inscription_invalide_repond_400_en_francais(client, champ, valeur):
    reponse = client.post("/api/auth/register", json={**INSCRIPTION, champ: valeur})
    assert reponse.status_code == 400
    assert isinstance(reponse.json()["detail"], str)
    assert reponse.json()["detail"].startswith("Champ invalide")


def test_connexion_retourne_un_jeton_et_le_profil(client):
    client.post("/api/auth/register", json=INSCRIPTION)
    reponse = client.post("/api/auth/login", json={
        "email": "KHADY.SARR@dit.sn", "mot_de_passe": INSCRIPTION["mot_de_passe"],
    })
    assert reponse.status_code == 200
    assert reponse.json()["token_type"] == "bearer"
    assert reponse.json()["utilisateur"]["prenom"] == "Khady"
    assert reponse.json()["access_token"]


@pytest.mark.parametrize("compte", [
    {**ETUDIANT, "mot_de_passe": "faux-mot-de-passe"},
    {**ETUDIANT, "email": "inconnu@dit.sn"},
])
def test_connexion_refusee_sans_reveler_ce_qui_est_faux(client, compte):
    reponse = client.post("/api/auth/login", json=compte)
    assert reponse.status_code == 401
    assert reponse.json()["detail"] == "E-mail ou mot de passe incorrect"


def test_connexion_refusee_pour_un_compte_desactive(client, db):
    db.scalar(select(Utilisateur).where(Utilisateur.email == ETUDIANT["email"])).actif = False
    db.commit()
    assert client.post("/api/auth/login", json=ETUDIANT).status_code == 401


@pytest.fixture
def api_protegee(client):
    """Petite API de test : une route réservée aux bibliothécaires."""
    mini = FastAPI()

    @mini.get("/guichet")
    def guichet(utilisateur: Utilisateur = Depends(exiger_role(Role.BIBLIOTHECAIRE))):
        return {"email": utilisateur.email}

    return TestClient(mini)


def test_role_autorise(client, api_protegee):
    reponse = api_protegee.get("/guichet", headers=entetes(client, BIBLIOTHECAIRE))
    assert reponse.json() == {"email": BIBLIOTHECAIRE["email"]}


def test_role_interdit(client, api_protegee):
    reponse = api_protegee.get("/guichet", headers=entetes(client, ETUDIANT))
    assert reponse.status_code == 403


def jeton_forge(secret=JWT_SECRET, duree=timedelta(hours=1), sub="2"):
    return jwt.encode({"sub": sub, "exp": maintenant() + duree}, secret, algorithm="HS256")


@pytest.mark.parametrize("entete", [
    {},
    {"Authorization": "Bearer n-importe-quoi"},
    {"Authorization": f"Bearer {jeton_forge(secret='x' * 40)}"},
    {"Authorization": f"Bearer {jeton_forge(duree=timedelta(seconds=-1))}"},
    {"Authorization": f"Bearer {jeton_forge(sub='999999')}"},
])
def test_acces_sans_jeton_valable(client, api_protegee, entete):
    reponse = api_protegee.get("/guichet", headers=entete)
    assert reponse.status_code == 401
    assert isinstance(reponse.json()["detail"], str)


def test_un_compte_desactive_perd_ses_acces(client, db, api_protegee):
    acces = entetes(client, BIBLIOTHECAIRE)
    db.scalar(select(Utilisateur).where(Utilisateur.email == BIBLIOTHECAIRE["email"])).actif = False
    db.commit()
    assert api_protegee.get("/guichet", headers=acces).status_code == 401
