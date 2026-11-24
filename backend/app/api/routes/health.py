import logging
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.schemas.common import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["salud"])


def _database_status(db: Session) -> str:
    try:
        db.execute(text("SELECT 1"))
        return "ok"
    except Exception:
        logger.exception("Fallo al consultar la base de datos")
        return "error"


def _ollama_status() -> str:
    if not settings.ollama_enabled:
        return "deshabilitado"
    try:
        r = httpx.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=2.0)
        return "ok" if r.status_code == 200 else "no_disponible"
    except httpx.HTTPError:
        return "no_disponible"


def _notifications_mode() -> str:
    """Usa el modo efectivo del servicio (un archivo inválido cae a 'simulado')."""
    path = settings.firebase_credentials_path.strip()
    if not (path and Path(path).is_file()):
        return "simulado"
    try:
        from app.services.notifications import get_notification_service

        return get_notification_service().mode
    except Exception:
        logger.exception("No se pudo determinar el modo de notificaciones")
        return "simulado"


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)) -> HealthResponse:
    return HealthResponse(
        api="ok",
        database=_database_status(db),
        ollama=_ollama_status(),
        notifications=_notifications_mode(),
    )
