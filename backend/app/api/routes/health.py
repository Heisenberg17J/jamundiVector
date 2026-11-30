import logging
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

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
        r = httpx.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags",
                      timeout=httpx.Timeout(2.0, connect=1.0))
        return "ok" if r.status_code == 200 else "no_disponible"
    except Exception:  # HTTPError, InvalidURL, etc.: /health nunca debe fallar por Ollama
        return "no_disponible"


_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="notif-mode")


def _notifications_mode() -> str:
    """Modo efectivo del servicio (archivo o ADC); credencial inválida cae a 'simulado'.

    Si aún no se inicializó, la resolución corre en un hilo con tope de ~3 s (el hilo sigue y cachea).
    """
    try:
        from app.services.notifications import get_notification_service

        svc = get_notification_service()
        if svc.cached_mode is not None:
            return svc.cached_mode
        if not svc.configured:
            return "simulado"
        return _executor.submit(lambda: svc.mode).result(timeout=3.0)
    except FutureTimeout:
        logger.warning("Resolver el modo de notificaciones tardó más de 3 s")
        return "simulado"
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
