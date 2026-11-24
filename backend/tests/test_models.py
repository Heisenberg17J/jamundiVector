from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.models import Report


def _report(**kw) -> Report:
    base = dict(
        description="Llantas con agua acumulada en un lote",
        source_type="citizen_report",
        reported_at=datetime.now(UTC),
        geom=func.ST_SetSRID(func.ST_MakePoint(-76.54, 3.26), 4326),
    )
    base.update(kw)
    return Report(**base)


def test_reporte_guarda_srid_4326(db):
    r = _report()
    db.add(r)
    db.commit()
    srid, lat, lon = db.execute(
        select(func.ST_SRID(Report.geom), func.ST_Y(Report.geom), func.ST_X(Report.geom))
    ).one()
    assert srid == 4326
    assert (round(lat, 4), round(lon, 4)) == (3.26, -76.54)
    assert r.status == "nuevo" and r.priority_score == 50 and r.priority_level == "media"
    assert r.classification_status == "pendiente"


def test_check_descripcion_corta_rechazada_por_bd(db):
    db.add(_report(description="corta"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_check_estado_invalido_rechazado_por_bd(db):
    db.add(_report(status="inventado"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_borrar_reporte_borra_clasificaciones(db):
    r = _report()
    db.add(r)
    db.commit()
    db.execute(
        text("INSERT INTO classifications (report_id, model_name, is_valid) VALUES (:id, 'm', true)"),
        {"id": r.id},
    )
    db.commit()
    db.execute(text("DELETE FROM reports WHERE id = :id"), {"id": r.id})
    db.commit()
    assert db.execute(text("SELECT count(*) FROM classifications")).scalar() == 0
