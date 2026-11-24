from sqlalchemy import text

EXPECTED = {"neighborhoods", "reports", "classifications", "interventions", "notification_logs"}


def test_migracion_crea_las_5_tablas(db):
    rows = db.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).scalars().all()
    assert EXPECTED <= set(rows)


def test_postgis_habilitado(db):
    assert db.execute(text("SELECT extname FROM pg_extension WHERE extname = 'postgis'")).scalar() == "postgis"


def test_indices_espaciales_sin_duplicar(db):
    rows = db.execute(text(
        "SELECT indexname FROM pg_indexes WHERE schemaname='public' AND indexdef ILIKE '%gist%'"
    )).scalars().all()
    assert sorted(rows) == ["ix_neighborhoods_geom", "ix_reports_geom"]
