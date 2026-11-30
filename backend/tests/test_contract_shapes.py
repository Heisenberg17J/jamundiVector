"""Forma EXACTA de las respuestas reales frente a docs/api-contract.md (claves y tipos, no valores)."""
import re
import uuid
from datetime import datetime

import pytest
from sqlalchemy import func

from app.models import Classification, Neighborhood
from app.services import classification

P = "/api/v1"

REPORT_KEYS = {
    "id", "description", "category", "status", "classification_status", "priority_score", "priority_level",
    "source_type", "reported_at", "created_at", "latitude", "longitude", "neighborhood_id", "classification", "photo_url",
}
CLASSIFICATION_KEYS = {"category", "observed_factors", "suggested_priority", "justification", "is_valid"}
STATUS_CHANGE_KEYS = {"from_status", "to_status", "note", "operator_name", "created_at"}
STATUSES = {"nuevo", "en_revision", "asignado", "atendido", "descartado"}
PRIORITIES = {"baja", "media", "alta"}
CATEGORIES = {"recipiente_con_agua", "llantas", "residuos", "canal_o_charco", "otro"}
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _iso_tz(v: str) -> bool:
    return datetime.fromisoformat(v.replace("Z", "+00:00")).tzinfo is not None


def assert_report(j: dict, *, detail: bool = False) -> None:
    expected = REPORT_KEYS | ({"history"} if detail else set())
    assert set(j) == expected, f"claves: sobran {set(j) - expected}, faltan {expected - set(j)}"
    assert UUID_RE.match(j["id"]) and isinstance(j["description"], str)
    assert j["category"] is None or j["category"] in CATEGORIES
    assert j["status"] in STATUSES and j["priority_level"] in PRIORITIES
    assert j["classification_status"] in {"pendiente", "clasificado", "fallida"}
    assert j["source_type"] in {"synthetic", "citizen_report"}
    assert isinstance(j["priority_score"], int) and not isinstance(j["priority_score"], bool)
    assert 0 <= j["priority_score"] <= 100
    assert _is_num(j["latitude"]) and _is_num(j["longitude"])
    assert _iso_tz(j["reported_at"]) and _iso_tz(j["created_at"])
    assert j["neighborhood_id"] is None or UUID_RE.match(j["neighborhood_id"])
    assert j["photo_url"] is None or j["photo_url"] == f"/reports/{j['id']}/photo"  # v1.1 aditivo
    c = j["classification"]
    if c is not None:
        assert set(c) == CLASSIFICATION_KEYS
        assert c["category"] in CATEGORIES and c["suggested_priority"] in PRIORITIES
        assert isinstance(c["observed_factors"], list) and len(c["observed_factors"]) <= 5
        assert all(isinstance(f, str) and len(f) <= 60 for f in c["observed_factors"])
        assert isinstance(c["justification"], str) and len(c["justification"]) <= 300
        assert isinstance(c["is_valid"], bool)
    if detail:
        assert isinstance(j["history"], list)
        for h in j["history"]:
            assert set(h) == STATUS_CHANGE_KEYS
            assert h["from_status"] in STATUSES and h["to_status"] in STATUSES
            assert isinstance(h["note"], str) and isinstance(h["operator_name"], str) and _iso_tz(h["created_at"])


@pytest.fixture
def datos(client, db, monkeypatch):
    """Un sector demo, un reporte ciudadano clasificado con historial y otro sin clasificar a ~100 m."""
    monkeypatch.setattr(classification, "classify_report", lambda rid: None)
    db.add(Neighborhood(
        name="Sector Demo A", source_name="Geometría de demostración (ficticia)", is_demo=True,
        geom=func.ST_GeomFromText("POLYGON((-76.55 3.25, -76.53 3.25, -76.53 3.27, -76.55 3.27, -76.55 3.25))", 4326)))
    db.commit()
    a = client.post(f"{P}/reports", json={"description": "Llantas con agua acumulada detrás de la cancha",
                                          "category": "llantas", "latitude": 3.2600, "longitude": -76.54}).json()
    b = client.post(f"{P}/reports", json={"description": "Charco estancado junto al canal de drenaje",
                                          "latitude": 3.2605, "longitude": -76.54}).json()
    db.add(Classification(report_id=uuid.UUID(a["id"]), model_name="m", category="llantas",
                          factors=["agua acumulada"], suggested_priority="alta", justification="Hay agua",
                          is_valid=True))
    db.commit()
    assert client.patch(f"{P}/reports/{a['id']}/status",
                        json={"to_status": "en_revision", "note": "visita", "operator_name": "ana"}).status_code == 200
    return a, b


def test_post_report_shape(client, monkeypatch):
    monkeypatch.setattr(classification, "classify_report", lambda rid: None)
    r = client.post(f"{P}/reports", json={"description": "Llantas con agua acumulada", "latitude": 3.26, "longitude": -76.54})
    assert r.status_code == 201
    assert_report(r.json())


def test_report_detail_shape(client, datos):
    a, _ = datos
    j = client.get(f"{P}/reports/{a['id']}").json()
    assert_report(j, detail=True)
    assert len(j["history"]) == 1 and j["classification"] is not None
    assert j["history"][0]["operator_name"] == "ana"


def test_paginated_shape(client, datos):
    j = client.get(f"{P}/reports?limit=1").json()
    assert set(j) == {"items", "total", "limit", "offset"}
    assert (j["total"], j["limit"], j["offset"]) == (2, 1, 0)
    assert len(j["items"]) == 1
    for it in client.get(f"{P}/reports").json()["items"]:
        assert_report(it)


def test_dashboard_summary_shape(client, datos):
    j = client.get(f"{P}/dashboard/summary").json()
    assert set(j) == {"total", "by_status", "by_priority", "pending", "attended",
                      "synthetic_count", "citizen_count", "generated_at"}
    assert set(j["by_status"]) == STATUSES and set(j["by_priority"]) == PRIORITIES
    assert all(isinstance(v, int) for v in [*j["by_status"].values(), *j["by_priority"].values()])
    assert _iso_tz(j["generated_at"])
    assert j["total"] == sum(j["by_status"].values()) == sum(j["by_priority"].values()) == 2


def test_reports_geojson_shape(client, datos):
    j = client.get(f"{P}/reports/geojson").json()
    assert set(j) == {"type", "features"} and j["type"] == "FeatureCollection" and len(j["features"]) == 2
    for f in j["features"]:
        assert set(f) == {"type", "geometry", "properties"} and f["type"] == "Feature"
        assert set(f["geometry"]) == {"type", "coordinates"} and f["geometry"]["type"] == "Point"
        lon, lat = f["geometry"]["coordinates"]
        assert -77 < lon < -76 and 3 < lat < 4  # [lon, lat]
        assert set(f["properties"]) == {"id", "status", "priority_level", "source_type", "category", "description", "reported_at"}


def test_neighborhoods_geojson_shape(client, datos):
    j = client.get(f"{P}/neighborhoods").json()
    assert set(j) == {"type", "features"} and j["type"] == "FeatureCollection" and len(j["features"]) == 1
    f = j["features"][0]
    assert set(f) == {"type", "geometry", "properties"} and f["type"] == "Feature"
    assert f["geometry"]["type"] == "Polygon" and set(f["geometry"]) == {"type", "coordinates"}
    assert set(f["properties"]) == {"id", "name", "is_demo", "source_name"}
    assert f["properties"]["is_demo"] is True and UUID_RE.match(f["properties"]["id"])


def test_nearby_shape(client, datos):
    a, b = datos
    j = client.get(f"{P}/reports/{a['id']}/nearby").json()
    assert isinstance(j, list) and [x["id"] for x in j] == [b["id"]]
    assert_report(j[0])


def test_notifications_test_shape(client):
    j = client.post(f"{P}/notifications/test").json()
    assert set(j) == {"mode", "result", "detail"}
    assert j["mode"] in {"real", "simulado"} and j["result"] in {"enviada", "fallida", "simulada"}
    assert isinstance(j["detail"], str)


def test_health_shape(client):
    j = client.get(f"{P}/health").json()
    assert set(j) == {"api", "database", "ollama", "notifications"}
    assert j["api"] == "ok" and j["database"] in {"ok", "error"}
    assert j["ollama"] in {"ok", "no_disponible", "deshabilitado"} and j["notifications"] in {"real", "simulado"}


def test_error_422_shape(client):
    r = client.post(f"{P}/reports", json={"description": "corta", "latitude": 99, "longitude": -76.54})
    assert r.status_code == 422
    j = r.json()
    assert set(j) == {"detail"} and isinstance(j["detail"], list) and j["detail"]
    for e in j["detail"]:
        assert set(e) == {"loc", "msg", "type"}
        assert isinstance(e["loc"], list) and e["loc"][0] == "body" and isinstance(e["msg"], str)
    assert {e["loc"][1] for e in j["detail"]} == {"description", "latitude"}


def test_error_404_shape(client):
    for path in (f"/reports/{uuid.uuid4()}", "/reports/no-es-uuid", f"/reports/{uuid.uuid4()}/nearby"):
        r = client.get(P + path)
        assert r.status_code == 404
        assert set(r.json()) == {"detail"} and isinstance(r.json()["detail"], str)


def test_error_409_shape(client, datos):
    a, _ = datos
    r = client.patch(f"{P}/reports/{a['id']}/status", json={"to_status": "nuevo"})
    assert r.status_code == 409
    assert set(r.json()) == {"detail"} and r.json()["detail"] == "Transición no permitida: en_revision -> nuevo"
    r = client.delete(f"{P}/reports/{a['id']}")  # citizen_report no se puede borrar
    assert r.status_code == 409 and set(r.json()) == {"detail"} and isinstance(r.json()["detail"], str)
