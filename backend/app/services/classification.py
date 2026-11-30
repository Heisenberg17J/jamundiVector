"""Orquestación de la clasificación asistida (docs/architecture.md §5). Nunca lanza fuera de classify_report."""
import logging
import uuid

from sqlalchemy import func, select

import app.db.session as session_mod
from app.core.config import settings
from app.models.classification import Classification
from app.models.report import Report
from app.services import notifications
from app.services.ollama_client import (
    ClassificationOutput,
    OllamaClient,
    OllamaInvalidOutput,
    OllamaUnavailable,
)
from app.services.priority import compute_priority, count_neighbors

logger = logging.getLogger(__name__)
RAW_MAX = 4000


def get_ollama_client() -> OllamaClient:
    """Fábrica, sobreescribible en pruebas."""
    return OllamaClient(settings.ollama_base_url, settings.ollama_model, settings.ollama_timeout_s)


def _trim(raw: str | None) -> str | None:
    return raw[:RAW_MAX] if raw else None


def _attempt(report_id, justification, raw=None, output: ClassificationOutput | None = None) -> Classification:
    if output is not None:
        return Classification(
            report_id=report_id, model_name=settings.ollama_model, category=output.category,
            factors=list(output.observed_factors), suggested_priority=output.suggested_priority,
            justification=output.justification, is_valid=True, raw_response=_trim(raw),
        )
    return Classification(
        report_id=report_id, model_name=settings.ollama_model, category=None, factors=[],
        suggested_priority=None, justification=justification, is_valid=False, raw_response=_trim(raw),
    )


def _classify(db, report_id: uuid.UUID) -> bool:
    """Devuelve True si el reporte pasó a prioridad alta (hay que notificar)."""
    description = db.scalar(select(Report.description).where(Report.id == report_id))
    if description is None:
        logger.warning("classify_report: reporte %s no existe", report_id)
        return False
    db.rollback()  # no mantener una transacción abierta mientras Ollama responde (hasta 60 s)

    output: ClassificationOutput | None = None
    raw: str | None = None
    justification = ""
    if not settings.ollama_enabled:
        justification = "Clasificación automática deshabilitada"
    else:
        try:
            output, raw = get_ollama_client().classify(description)
        except OllamaUnavailable as exc:
            justification = f"Ollama no disponible: {exc}"[:300]
        except OllamaInvalidOutput as exc:
            justification = f"Salida inválida del modelo: {exc}"[:300]
            raw = exc.raw
        except Exception as exc:  # cualquier otro fallo del adaptador
            logger.exception("classify_report: error inesperado en el cliente")
            justification = f"Error inesperado: {type(exc).__name__}"[:300]

    # Fase de escritura: se bloquea la fila para serializar clasificaciones simultáneas del mismo reporte.
    # `previous_level` se lee YA bajo el bloqueo: así, si otra tarea acaba de subirlo a 'alta', esta no
    # vuelve a notificar. Solo se tocan los campos propios de la clasificación (no `status`).
    report = db.execute(
        select(Report).where(Report.id == report_id).with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if report is None:  # eliminado mientras se clasificaba
        db.rollback()
        return False
    previous_level = report.priority_level
    db.add(_attempt(report_id, justification, raw, output))
    if output is not None:
        report.classification_status = "clasificado"
        if report.category is None:
            report.category = output.category
    else:
        report.classification_status = "fallida"
    db.flush()
    neighbors = count_neighbors(db, report_id)
    score, level = compute_priority(output.suggested_priority if output else None, neighbors)
    report.priority_score = score
    report.priority_level = level
    report.updated_at = func.now()
    db.commit()
    return level == "alta" and previous_level != "alta"


def classify_report(report_id: uuid.UUID) -> None:
    """Abre su PROPIA sesión. Nunca lanza: todo fallo termina en 'fallida' + fila is_valid=false."""
    db = None
    try:
        db = session_mod.SessionLocal()
        became_high = _classify(db, report_id)
    except Exception:
        logger.exception("classify_report: fallo al clasificar %s", report_id)
        _mark_failed(db, report_id)
        return
    try:
        if became_high:
            try:
                notifications.get_notification_service().notify_high_priority(db, report_id)
            except Exception:
                logger.exception("classify_report: fallo al notificar prioridad alta de %s", report_id)
    finally:
        try:
            db.close()
        except Exception:
            pass


def _mark_failed(db, report_id) -> None:
    """Último recurso: que el reporte no quede 'pendiente' para siempre."""
    try:
        if db is None:
            db = session_mod.SessionLocal()
        db.rollback()
        report = db.get(Report, report_id)
        if report is not None and report.classification_status == "pendiente":
            report.classification_status = "fallida"
            db.add(_attempt(report_id, "Error interno al clasificar"))
            db.commit()
    except Exception:
        logger.exception("classify_report: no se pudo marcar como fallida %s", report_id)
        try:
            db.rollback()
        except Exception:
            pass
    finally:
        try:
            db.close()
        except Exception:
            pass
