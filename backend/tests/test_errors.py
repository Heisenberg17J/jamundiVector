import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import register_exception_handlers
from app.schemas import CreateReportInput


def _app() -> FastAPI:
    a = FastAPI()
    register_exception_handlers(a)

    @a.post("/x")
    def x(body: CreateReportInput):
        return {}

    @a.get("/u/{rid}")
    def u(rid: uuid.UUID):
        return {}

    @a.get("/boom")
    def boom():
        raise RuntimeError("detalle interno")

    return a


def _msgs(r):
    return {tuple(e["loc"]): e for e in r.json()["detail"]}


def test_422_formato_y_mensajes_en_espanol():
    c = TestClient(_app())
    r = c.post("/x", json={"description": "corta", "latitude": 95, "longitude": -200,
                           "category": "nada", "reported_at": "2999-01-01T00:00:00Z"})
    assert r.status_code == 422
    m = _msgs(r)
    assert set(m[("body", "description")]) == {"loc", "msg", "type"}
    assert "entre 10 y 1000" in m[("body", "description")]["msg"]
    assert "Latitud" in m[("body", "latitude")]["msg"]
    assert "Longitud" in m[("body", "longitude")]["msg"]
    assert "permitidos" in m[("body", "category")]["msg"]
    assert m[("body", "reported_at")]["msg"] == "La fecha del reporte no puede estar en el futuro"


def test_422_campo_faltante():
    r = TestClient(_app()).post("/x", json={})
    assert _msgs(r)[("body", "description")]["msg"] == "Campo obligatorio"


def test_422_uuid_invalido():
    r = TestClient(_app()).get("/u/no-es-uuid")
    assert r.status_code == 422 and "UUID" in r.json()["detail"][0]["msg"]


def test_500_generico_sin_detalles():
    r = TestClient(_app(), raise_server_exceptions=False).get("/boom")
    assert r.status_code == 500 and r.json() == {"detail": "Error interno del servidor"}
