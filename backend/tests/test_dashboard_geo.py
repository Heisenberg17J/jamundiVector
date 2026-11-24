"""Pruebas de /dashboard/summary y /neighborhoods."""
from datetime import UTC, datetime

from sqlalchemy import func

from app.models import Neighborhood, Report
from app.services import classification

P = "/api/v1"
STATUSES = {"nuevo", "en_revision", "asignado", "atendido", "descartado"}


def _add(db, source="synthetic", status="nuevo", priority="media"):
    r = Report(description="Llantas con agua acumulada", status=status, priority_level=priority,
               source_type=source, reported_at=datetime.now(UTC),
               geom=func.ST_SetSRID(func.ST_MakePoint(-76.54, 3.26), 4326))
    db.add(r)
    db.commit()
    return r


def test_dashboard_vacio_tiene_todas_las_claves(client):
    j = client.get(f"{P}/dashboard/summary").json()
    assert j["total"] == 0
    assert j["by_status"] == dict.fromkeys(STATUSES, 0)
    assert j["by_priority"] == {"baja": 0, "media": 0, "alta": 0}
    assert (j["pending"], j["attended"], j["synthetic_count"], j["citizen_count"]) == (0, 0, 0, 0)
    assert datetime.fromisoformat(j["generated_at"]).tzinfo is not None


def test_dashboard_conteos_exactos(client, db, monkeypatch):
    monkeypatch.setattr(classification, "classify_report", lambda rid: None)
    _add(db, "synthetic", "nuevo", "alta")
    _add(db, "synthetic", "atendido", "baja")
    r3 = _add(db, "synthetic", "asignado", "media")
    created = client.post(f"{P}/reports", json={
        "description": "Charco estancado junto al canal", "latitude": 3.26, "longitude": -76.54}).json()

    j = client.get(f"{P}/dashboard/summary").json()
    assert j["total"] == 4
    assert j["by_status"] == {"nuevo": 2, "en_revision": 0, "asignado": 1, "atendido": 1, "descartado": 0}
    assert j["by_priority"] == {"baja": 1, "media": 2, "alta": 1}
    assert (j["pending"], j["attended"]) == (2, 1)
    assert (j["synthetic_count"], j["citizen_count"]) == (3, 1)

    assert client.patch(f"{P}/reports/{created['id']}/status", json={"to_status": "en_revision"}).status_code == 200
    assert client.patch(f"{P}/reports/{r3.id}/status", json={"to_status": "atendido"}).status_code == 200
    j = client.get(f"{P}/dashboard/summary").json()
    assert j["by_status"] == {"nuevo": 1, "en_revision": 1, "asignado": 0, "atendido": 2, "descartado": 0}
    assert (j["pending"], j["attended"], j["total"]) == (2, 2, 4)

    assert client.delete(f"{P}/reports/{r3.id}").status_code == 204
    j = client.get(f"{P}/dashboard/summary").json()
    assert (j["total"], j["synthetic_count"], j["by_status"]["atendido"]) == (3, 2, 1)


def test_neighborhoods(client, db):
    assert client.get(f"{P}/neighborhoods").json() == {"type": "FeatureCollection", "features": []}
    db.add(Neighborhood(
        name="Sector Demo A", source_name="Geometría de demostración (ficticia)", is_demo=True,
        geom=func.ST_GeomFromText("POLYGON((-76.55 3.25, -76.53 3.25, -76.53 3.27, -76.55 3.27, -76.55 3.25))", 4326)))
    db.commit()
    j = client.get(f"{P}/neighborhoods").json()
    assert j["type"] == "FeatureCollection" and len(j["features"]) == 1
    f = j["features"][0]
    assert f["geometry"]["type"] == "Polygon"
    ring = f["geometry"]["coordinates"][0]
    assert ring[0] == ring[-1] == [-76.55, 3.25]
    assert set(f["properties"]) == {"id", "name", "is_demo", "source_name"}
    assert f["properties"]["name"] == "Sector Demo A" and f["properties"]["is_demo"] is True
