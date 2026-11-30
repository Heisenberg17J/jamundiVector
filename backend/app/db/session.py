"""Engine y sesión de SQLAlchemy (síncrono)."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# hide_parameters: que un error SQL no vuelque en los logs los valores (p. ej. descripciones ciudadanas).
# connect_timeout: /health y las peticiones no deben colgarse si la BD no responde.
engine = create_engine(settings.database_url, pool_pre_ping=True, hide_parameters=True,
                       connect_args={"connect_timeout": 5})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Dependencia de FastAPI: una sesión por petición."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
