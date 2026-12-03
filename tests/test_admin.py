from datetime import datetime, timedelta

import pytest

from conftest import se_connecter

AGENT = {"nom": "Gueye", "prenom": "Ibrahima", "email": "I.Gueye@biblioticket.sn",
         "mot_de_passe": "mot-de-passe-agent"}
PARAMETRES = {"duree_validite_h": 24, "quota_tickets": 5, "duree_pret_j": 7}
BASE = "/api/admin/bibliothecaires"


@pytest.fixture
def admin(client):
    return se_connecter(client, "admin@biblioticket.sn", "admin-test-123")


def connexion(client, mot_de_passe=AGENT["mot_de_passe"]):
    return client.post("/api/auth/login", json={"email": AGENT["email"], "mot_de_passe": mot_de_passe})


def test_creer_un_bibliothecaire_qui_peut_se_connecter(client, admin):
    reponse = client.post(BASE, json=AGENT, headers=admin)
    assert reponse.status_code == 201
    assert reponse.json()["email"] == "i.gueye@biblioticket.sn"
    assert reponse.json()["actif"] is True
    assert not any("mot_de_passe" in cle for cle in reponse.json())
    assert connexion(client).json()["utilisateur"]["role"] == "BIBLIOTHECAIRE"


def test_la_liste_ne_contient_que_les_bibliothecaires(client, admin):
    client.post(BASE, json=AGENT, headers=admin)
    liste = client.get(BASE, headers=admin).json()
    assert sorted(a["email"] for a in liste) == ["bibliothecaire@biblioticket.sn", "i.gueye@biblioticket.sn"]


def test_email_deja_utilise(client, admin):
    reponse = client.post(BASE, json={**AGENT, "email": "etudiant@biblioticket.sn"}, headers=admin)
    assert reponse.status_code == 409


def test_modifier_puis_desactiver_un_compte(client, admin):
    agent = client.post(BASE, json=AGENT, headers=admin).json()["id"]
    modifie = client.patch(f"{BASE}/{agent}", json={"nom": "Diagne", "mot_de_passe": "nouveau-secret-1"},
                           headers=admin).json()
    assert (modifie["nom"], modifie["prenom"]) == ("Diagne", "Ibrahima")
    assert connexion(client).status_code == 401
    assert connexion(client, "nouveau-secret-1").status_code == 200

    desactive = client.patch(f"{BASE}/{agent}", json={"actif": False}, headers=admin).json()
    assert desactive["actif"] is False
    assert connexion(client, "nouveau-secret-1").status_code == 401


def test_modification_refusee_vers_un_email_pris(client, admin):
    agent = client.post(BASE, json=AGENT, headers=admin).json()["id"]
    reponse = client.patch(f"{BASE}/{agent}", json={"email": "admin@biblioticket.sn"}, headers=admin)
    assert reponse.status_code == 409


@pytest.mark.parametrize("corps", [{"nom": None}, {"actif": None}, {"mot_de_passe": "court"}])
def test_modification_invalide(client, admin, corps):
    agent = client.post(BASE, json=AGENT, headers=admin).json()["id"]
    assert client.patch(f"{BASE}/{agent}", json=corps, headers=admin).status_code == 400


@pytest.mark.parametrize("identifiant", [1, 3, 999999])  # administrateur, étudiant, inconnu
def test_seuls_les_bibliothecaires_sont_modifiables(client, admin, identifiant):
    reponse = client.patch(f"{BASE}/{identifiant}", json={"actif": False}, headers=admin)
    assert reponse.status_code == 404


def test_lire_et_modifier_les_parametres(client, admin, etudiant, nouveau_livre):
    chemin = "/api/admin/parametres"
    assert client.get(chemin, headers=admin).json() == {
        "duree_validite_h": 48, "quota_tickets": 3, "duree_pret_j": 14}
    assert client.put(chemin, json=PARAMETRES, headers=admin).json() == PARAMETRES
    ticket = client.post("/api/tickets", json={"livre_id": nouveau_livre()}, headers=etudiant).json()
    duree = datetime.fromisoformat(ticket["date_expiration"]) - datetime.fromisoformat(ticket["date_reservation"])
    assert duree == timedelta(hours=24)


@pytest.mark.parametrize("champ, valeur", [
    ("duree_validite_h", 0), ("quota_tickets", -1), ("duree_pret_j", 10_000), ("quota_tickets", "beaucoup"),
])
def test_parametres_hors_limites(client, admin, champ, valeur):
    reponse = client.put("/api/admin/parametres", json={**PARAMETRES, champ: valeur}, headers=admin)
    assert reponse.status_code == 400
    assert champ in reponse.json()["detail"]


@pytest.mark.parametrize("methode, chemin", [
    ("get", BASE), ("post", BASE), ("patch", BASE + "/2"),
    ("get", "/api/admin/parametres"), ("put", "/api/admin/parametres"),
])
def test_reserve_a_l_administrateur(client, bibliothecaire, methode, chemin):
    assert getattr(client, methode)(chemin, headers=bibliothecaire).status_code == 403
    assert getattr(client, methode)(chemin).status_code == 401
