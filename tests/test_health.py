from app.routers import health


def test_vivacite(client):
    reponse = client.get("/health/live")
    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "ok"


def test_sante_avec_base(client):
    reponse = client.get("/health")
    assert reponse.status_code == 200
    assert reponse.json()["base"] == "ok"


def test_sante_sans_base(client, monkeypatch):
    monkeypatch.setattr(health, "assurer_initialisation", lambda: False)
    assert client.get("/health").status_code == 503
    assert client.get("/health/live").status_code == 200
