"""Pruebas de integración de /reports contra PostGIS real."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.models import Classification, Intervention, Neighborhood, Report
from app.schemas.enums import TRANSITIONS
from app.services import classification

LAT, LON = 3.26, -76.54
P = "/api/v1"


@pytest.fixture(autouse=True)
def fake_classify(monkeypatch):
    calls: list[uuid.UUID] = []
    monkeypatch.setattr(classification, "classify_report", lambda rid: calls.append(rid))
    return calls


def make(db, *, source="synthetic", status="nuevo", priority="media", category=None,
         lat=LAT, lon=LON, reported_at=None, created_at=None, description="Llantas con agua acumulada"):
    r = Report(
        description=description, category=category, status=status, priority_level=priority,
        source_type=source, reported_at=reported_at or datetime.now(UTC),
        geom=func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326),
    )
    if created_at:
        r.created_at = created_at
    db.add(r)
    db.commit()
    return r


def body(**kw):
    base = {"description": "Llantas con agua acumulada detrás de la cancha", "category": "llantas",
            "latitude": 3.2612, "longitude": -76.5401}
    base.update(kw)
    return base


# ---------------------------------------------------------------- POST

def test_post_valido_201_y_persistencia(client, db, fake_classify):
    r = client.post(f"{P}/reports", json=body())
    assert r.status_code == 201
    j = r.json()
    assert j["status"] == "nuevo" and j["classification_status"] == "pendiente"
    assert j["priority_score"] == 50 and j["priority_level"] == "media"
    assert j["source_type"] == "citizen_report" and j["classification"] is None
    assert j["neighborhood_id"] is None
    assert (j["latitude"], j["longitude"]) == (3.2612, -76.5401)
    assert j["reported_at"].endswith(("Z", "+00:00"))
    srid, lat, lon = db.execute(
        select(func.ST_SRID(Report.geom), func.ST_Y(Report.geom), func.ST_X(Report.geom))
        .where(Report.id == uuid.UUID(j["id"]))).one()
    assert (srid, round(lat, 4), round(lon, 4)) == (4326, 3.2612, -76.5401)
    assert fake_classify == [uuid.UUID(j["id"])]  # tarea en segundo plano agendada


def test_post_reported_at_explicito(client):
    ts = (datetime.now(UTC) - timedelta(days=2)).replace(microsecond=0)
    r = client.post(f"{P}/reports", json=body(reported_at=ts.isoformat()))
    assert datetime.fromisoformat(r.json()["reported_at"]) == ts


@pytest.mark.parametrize("payload,field,msg_part", [
    ({"description": ""}, "description", "entre 10 y 1000"),
    ({"description": "123456789"}, "description", "entre 10 y 1000"),
    ({"description": "x" * 1001}, "description", "entre 10 y 1000"),
    ({"latitude": 91}, "latitude", "Latitud fuera de rango"),
    ({"longitude": -181}, "longitude", "Longitud fuera de rango"),
])
def test_post_invalido_422(client, payload, field, msg_part):
    r = client.post(f"{P}/reports", json=body(**payload))
    assert r.status_code == 422
    err = r.json()["detail"][0]
    assert err["loc"] == ["body", field]
    assert msg_part in err["msg"]


def test_post_invalido_no_agenda_tarea(client, fake_classify):
    client.post(f"{P}/reports", json=body(description="corta"))
    assert fake_classify == []


def test_post_asigna_sector(client, db):
    db.execute(Neighborhood.__table__.insert().values(
        name="Sector T", source_name="test",
        geom=func.ST_GeomFromText("POLYGON((-76.55 3.25, -76.53 3.25, -76.53 3.27, -76.55 3.27, -76.55 3.25))", 4326)))
    db.commit()
    nid = str(db.scalar(select(Neighborhood.id)))
    dentro = client.post(f"{P}/reports", json=body()).json()
    fuera = client.post(f"{P}/reports", json=body(latitude=3.5, longitude=-76.0)).json()
    assert dentro["neighborhood_id"] == nid
    assert fuera["neighborhood_id"] is None


def test_background_task_que_falla_no_rompe_post(client, monkeypatch):
    def boom(rid):
        raise NotImplementedError
    monkeypatch.setattr(classification, "classify_report", boom)
    from fastapi.testclient import TestClient

    from app.main import app
    with TestClient(app, raise_server_exceptions=False) as c:
        assert c.post(f"{P}/reports", json=body()).status_code == 201


# ---------------------------------------------------------------- GET lista

def test_lista_orden_paginacion_total(client, db):
    now = datetime.now(UTC)
    ids = [str(make(db, created_at=now - timedelta(minutes=i)).id) for i in range(5)]
    j = client.get(f"{P}/reports?limit=2&offset=1").json()
    assert (j["total"], j["limit"], j["offset"]) == (5, 2, 1)
    assert [i["id"] for i in j["items"]] == ids[1:3]  # created_at DESC
    j = client.get(f"{P}/reports").json()
    assert j["limit"] == 50 and len(j["items"]) == 5


def test_lista_limit_recortado_a_200_y_invalidos(client):
    assert client.get(f"{P}/reports?limit=500").json()["limit"] == 200
    assert client.get(f"{P}/reports?limit=0").status_code == 422
    assert client.get(f"{P}/reports?offset=-1").status_code == 422


def test_lista_filtros(client, db):
    now = datetime.now(UTC)
    make(db, status="nuevo", priority="alta", category="llantas", source="synthetic",
         reported_at=now - timedelta(days=10))
    make(db, status="atendido", priority="baja", category="residuos", source="citizen_report",
         reported_at=now - timedelta(days=1))
    make(db, status="nuevo", priority="media", category=None, source="citizen_report", reported_at=now)

    def total(q):
        return client.get(f"{P}/reports?{q}").json()["total"]

    assert total("status=nuevo") == 2
    assert total("priority_level=alta") == 1
    assert total("source_type=citizen_report") == 2
    assert total("category=residuos") == 1
    assert total("status=nuevo&source_type=citizen_report") == 1
    frm = (now - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    to = (now - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert total(f"date_from={frm}") == 2
    assert total(f"date_to={to}") == 1
    assert total(f"date_from={frm}&date_to={to}") == 0


@pytest.mark.parametrize("q", ["status=raro", "priority_level=x", "source_type=y", "category=z",
                               "date_from=ayer"])
def test_lista_filtro_invalido_422(client, q):
    assert client.get(f"{P}/reports?{q}").status_code == 422


def test_clasificacion_ultimo_intento_y_fallida(client, db):
    r = make(db)
    t0 = datetime.now(UTC)
    db.add(Classification(report_id=r.id, model_name="m", category="llantas", factors=["a"],
                          suggested_priority="alta", justification="viejo", is_valid=True,
                          created_at=t0 - timedelta(hours=1)))
    db.add(Classification(report_id=r.id, model_name="m", category="residuos", factors=["x", "y"],
                          suggested_priority="baja", justification="nuevo", is_valid=True, created_at=t0))
    r2 = make(db)
    db.add(Classification(report_id=r2.id, model_name="m", category=None, factors=[],
                          suggested_priority=None, justification=None, is_valid=False))
    r3 = make(db)
    db.commit()
    by_id = {i["id"]: i for i in client.get(f"{P}/reports").json()["items"]}
    assert by_id[str(r.id)]["classification"] == {
        "category": "residuos", "observed_factors": ["x", "y"], "suggested_priority": "baja",
        "justification": "nuevo", "is_valid": True}
    assert by_id[str(r2.id)]["classification"] == {
        "category": "otro", "observed_factors": [], "suggested_priority": "media",
        "justification": "Clasificación automática no disponible; requiere revisión manual.",
        "is_valid": False}
    assert by_id[str(r3.id)]["classification"] is None


# ---------------------------------------------------------------- detalle

def test_detalle_ok_y_404(client, db):
    r = make(db)
    j = client.get(f"{P}/reports/{r.id}").json()
    assert j["id"] == str(r.id) and j["history"] == []
    for bad in (str(uuid.uuid4()), "no-es-uuid"):
        res = client.get(f"{P}/reports/{bad}")
        assert res.status_code == 404 and res.json() == {"detail": "Reporte no encontrado"}


# ---------------------------------------------------------------- PATCH status

VALID = [(a, b) for a, bs in TRANSITIONS.items() for b in bs]


@pytest.mark.parametrize("frm,to", VALID)
def test_transiciones_validas(client, db, frm, to):
    r = make(db, status=frm)
    res = client.patch(f"{P}/reports/{r.id}/status",
                       json={"to_status": to, "note": "ok", "operator_name": "ana"})
    assert res.status_code == 200
    j = res.json()
    assert j["status"] == to
    assert len(j["history"]) == 1
    h = j["history"][0]
    assert (h["from_status"], h["to_status"], h["note"], h["operator_name"]) == (frm, to, "ok", "ana")
    assert db.scalar(select(func.count()).select_from(Intervention)) == 1


@pytest.mark.parametrize("frm,to", [("nuevo", "atendido"), ("atendido", "nuevo"), ("nuevo", "nuevo"),
                                    ("descartado", "en_revision")])
def test_transiciones_invalidas_409(client, db, frm, to):
    r = make(db, status=frm)
    res = client.patch(f"{P}/reports/{r.id}/status", json={"to_status": to})
    assert res.status_code == 409
    assert res.json() == {"detail": f"Transición no permitida: {frm} -> {to}"}
    assert db.scalar(select(func.count()).select_from(Intervention)) == 0
    db.expire_all()
    assert db.scalar(select(Report.status).where(Report.id == r.id)) == frm


def test_historial_orden_y_updated_at(client, db):
    r = make(db)
    before = db.scalar(select(Report.updated_at).where(Report.id == r.id))
    for to in ("en_revision", "asignado", "atendido"):
        res = client.patch(f"{P}/reports/{r.id}/status", json={"to_status": to})
        assert res.status_code == 200
    hist = client.get(f"{P}/reports/{r.id}").json()["history"]
    assert [h["to_status"] for h in hist] == ["en_revision", "asignado", "atendido"]
    assert hist[0]["operator_name"] == "operador"
    db.expire_all()
    assert db.scalar(select(Report.updated_at).where(Report.id == r.id)) > before


def test_patch_404_y_422(client, db):
    assert client.patch(f"{P}/reports/{uuid.uuid4()}/status", json={"to_status": "asignado"}).status_code == 404
    assert client.patch(f"{P}/reports/xyz/status", json={"to_status": "asignado"}).status_code == 404
    r = make(db)
    res = client.patch(f"{P}/reports/{r.id}/status", json={"to_status": "volando"})
    assert res.status_code == 422 and res.json()["detail"][0]["loc"] == ["body", "to_status"]


# ---------------------------------------------------------------- classify

def test_classify_202_agenda_tarea(client, db, fake_classify):
    r = make(db)
    db.execute(Report.__table__.update().where(Report.id == r.id).values(classification_status="fallida"))
    db.commit()
    res = client.post(f"{P}/reports/{r.id}/classify")
    assert res.status_code == 202
    assert res.json()["classification_status"] == "pendiente"
    assert fake_classify == [r.id]
    db.expire_all()
    assert db.scalar(select(Report.classification_status).where(Report.id == r.id)) == "pendiente"


def test_classify_404(client, fake_classify):
    assert client.post(f"{P}/reports/{uuid.uuid4()}/classify").status_code == 404
    assert client.post(f"{P}/reports/nope/classify").status_code == 404
    assert fake_classify == []


# ---------------------------------------------------------------- DELETE

def test_delete(client, db):
    s = make(db, source="synthetic")
    c = make(db, source="citizen_report")
    assert client.delete(f"{P}/reports/{s.id}").status_code == 204
    assert client.get(f"{P}/reports/{s.id}").status_code == 404
    res = client.delete(f"{P}/reports/{c.id}")
    assert res.status_code == 409
    assert res.json() == {"detail": "Solo se pueden eliminar reportes sintéticos"}
    assert client.delete(f"{P}/reports/{uuid.uuid4()}").status_code == 404
    assert client.delete(f"{P}/reports/zzz").status_code == 404


# ---------------------------------------------------------------- geojson

def test_geojson(client, db):
    a = make(db, status="nuevo", priority="alta", category="llantas", lat=3.2, lon=-76.5)
    make(db, status="atendido", priority="baja", source="citizen_report")
    j = client.get(f"{P}/reports/geojson").json()
    assert j["type"] == "FeatureCollection" and len(j["features"]) == 2
    f = next(x for x in j["features"] if x["properties"]["id"] == str(a.id))
    assert f["type"] == "Feature"
    assert f["geometry"] == {"type": "Point", "coordinates": [-76.5, 3.2]}  # [lon, lat]
    assert "T" in f["properties"].pop("reported_at")  # ISO 8601
    assert f["properties"] == {"id": str(a.id), "status": "nuevo", "priority_level": "alta",
                               "source_type": "synthetic", "category": "llantas",
                               "description": "Llantas con agua acumulada"}
    j = client.get(f"{P}/reports/geojson?status=atendido&source_type=citizen_report").json()
    assert len(j["features"]) == 1
    assert client.get(f"{P}/reports/geojson?status=zzz").status_code == 422


# ---------------------------------------------------------------- nearby

def test_nearby_distancias(client, db):
    ref = make(db, lat=3.2600, lon=-76.54)
    cerca = make(db, lat=3.2609, lon=-76.54)   # ~100 m
    lejos = make(db, lat=3.2645, lon=-76.54)   # ~500 m
    make(db, lat=3.30, lon=-76.54)             # ~4.4 km
    j = client.get(f"{P}/reports/{ref.id}/nearby").json()  # 300 m por defecto
    assert [x["id"] for x in j] == [str(cerca.id)]
    j = client.get(f"{P}/reports/{ref.id}/nearby?radius_m=600").json()
    assert [x["id"] for x in j] == [str(cerca.id), str(lejos.id)]
    assert str(ref.id) not in [x["id"] for x in j]
    j = client.get(f"{P}/reports/{ref.id}/nearby?radius_m=50").json()
    assert j == []
    j = client.get(f"{P}/reports/{ref.id}/nearby?radius_m=5000").json()
    assert len(j) == 3


def test_nearby_errores(client, db):
    assert client.get(f"{P}/reports/{uuid.uuid4()}/nearby").status_code == 404
    assert client.get(f"{P}/reports/abc/nearby").status_code == 404
    r = make(db)
    assert client.get(f"{P}/reports/{r.id}/nearby?radius_m=0").status_code == 422
    assert client.get(f"{P}/reports/{r.id}/nearby?radius_m=5001").status_code == 422
