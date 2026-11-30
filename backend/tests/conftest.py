"""Fixtures de prueba.

La BD de prueba sale de TEST_DATABASE_URL (variable de entorno o backend/.env). Para ejecutar pruebas en
paralelo sin chocar, cada agente usa su propia BD: jamundi_test, jamundi_test_b, _c o _d.
Ejemplo (PowerShell):  $env:TEST_DATABASE_URL="postgresql+psycopg://jamundi:jamundi_dev@localhost:5433/jamundi_test_b"

IMPORTANTE: los servicios que abren su propia sesión (p. ej. classify_report) deben usar
`import app.db.session as session_mod; session_mod.SessionLocal()` (búsqueda del atributo en tiempo de
ejecución) y NO `from app.db.session import SessionLocal`, o el parche del fixture `client` no les llega.
"""
import os
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

import app.db.session as session_mod
from alembic import command
from app.core.config import settings
from app.db.session import get_db
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or settings.test_database_url
TABLES = "notification_logs, interventions, classifications, reports, neighborhoods"


@pytest.fixture(scope="session")
def test_engine():
    if TEST_DATABASE_URL.rstrip("/").endswith("/jamundi"):
        raise RuntimeError("TEST_DATABASE_URL apunta a la BD de desarrollo; use jamundi_test*.")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["dburl"] = TEST_DATABASE_URL
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def TestSession(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(autouse=True)
def _clean_tables(test_engine):
    """Vacía las tablas antes de cada prueba."""
    with test_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES} CASCADE"))
    yield


@pytest.fixture
def db(TestSession):
    session = TestSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(TestSession, monkeypatch):
    """TestClient con get_db hacia la BD de prueba y SessionLocal parcheado (tareas en segundo plano)."""

    def _override_get_db():
        session = TestSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_mod, "SessionLocal", TestSession)
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
