from datetime import UTC, datetime

from sqlalchemy import Numeric, func, select

from app.models import Classification, Neighborhood, Report
from scripts.seed import build_reports, run_seed


def test_build_reports_es_reproducible():
    now = datetime(2026, 11, 23, tzinfo=UTC)
    a, b = build_reports(3.26, -76.54, now), build_reports(3.26, -76.54, now)
    assert a == b and len(a) == 24
    assert all(r["description"].endswith("(dato simulado).") for r in a)


def _snapshot(db):
    lat = func.round(func.ST_Y(Report.geom).cast(Numeric), 4)
    lon = func.round(func.ST_X(Report.geom).cast(Numeric), 4)
    rows = db.execute(select(Report.description, lat, lon).order_by(Report.description, lat, lon)).all()
    return [tuple(r) for r in rows]


def test_seed_dos_corridas_producen_lo_mismo(db):
    run_seed(db, do_reset=True)
    primera = _snapshot(db)
    run_seed(db, do_reset=True)
    segunda = _snapshot(db)
    assert primera == segunda and len(primera) == 24
    assert db.scalar(select(func.count()).select_from(Neighborhood).where(Neighborhood.is_demo.is_(True))) == 2
    validas = select(func.count()).select_from(Classification).where(
        Classification.model_name == "seed-sintetico", Classification.is_valid.is_(True))
    assert db.scalar(validas) == 24
    assert db.scalar(select(func.count()).select_from(Report).where(Report.neighborhood_id.is_not(None))) > 0


def test_seed_sin_reset_es_idempotente(db):
    run_seed(db, do_reset=True)
    assert run_seed(db)["skipped"] is True
    assert db.scalar(select(func.count()).select_from(Report)) == 24
