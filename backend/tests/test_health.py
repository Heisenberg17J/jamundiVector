from app.core.config import settings


def test_health_responde_con_las_claves(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"api", "database", "ollama", "notifications"}
    assert body["api"] == "ok" and body["database"] == "ok"
    assert body["ollama"] in {"ok", "no_disponible", "deshabilitado"}
    assert body["notifications"] in {"real", "simulado"}


def test_health_ollama_deshabilitado(client, monkeypatch):
    monkeypatch.setattr(settings, "ollama_enabled", False)
    assert client.get("/api/v1/health").json()["ollama"] == "deshabilitado"


def test_health_ollama_no_disponible(client, monkeypatch):
    monkeypatch.setattr(settings, "ollama_enabled", True)
    monkeypatch.setattr(settings, "ollama_base_url", "http://127.0.0.1:1")
    assert client.get("/api/v1/health").json()["ollama"] == "no_disponible"
