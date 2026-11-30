"""Adaptador FCM real / simulado + registro en notification_logs.

Modo REAL: (a) FIREBASE_CREDENTIALS_PATH apunta a un archivo existente (prioridad), o (b)
FIREBASE_USE_ADC=true con FIREBASE_PROJECT_ID (Application Default Credentials), y firebase_admin inicializa bien.
Modo SIMULADO: cualquier otro caso; nada se envía y cada intento queda registrado como 'simulada'.
La inicialización es perezosa y única (app de firebase_admin con nombre propio).
"""
import logging
import os
import threading
import uuid
from functools import lru_cache
from typing import Literal

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.notification_log import NotificationLog

logger = logging.getLogger(__name__)

FIREBASE_APP_NAME = "jamundi-eco-vector"
SIMULATED_DETAIL = "Notificación simulada; no se envió un push real (Firebase no configurado)."
TITLE = "JamundiEco-Vector"
# /health (en un hilo) y las rutas pueden resolver el modo a la vez: se serializa la inicialización.
_INIT_LOCK = threading.Lock()


def _init_firebase_app(credentials_path: str):
    """Devuelve la app de firebase_admin con nombre propio, reutilizándola si ya existe."""
    import firebase_admin
    from firebase_admin import credentials

    try:
        return firebase_admin.get_app(FIREBASE_APP_NAME)
    except ValueError:
        pass
    cred = credentials.Certificate(credentials_path)
    try:
        return firebase_admin.initialize_app(cred, name=FIREBASE_APP_NAME)
    except ValueError:  # otro hilo la creó entre get_app e initialize_app
        return firebase_admin.get_app(FIREBASE_APP_NAME)


def _export_google_env() -> None:
    """Exporta a os.environ las variables estándar de google-auth leídas desde .env (solo si no existían).

    pydantic-settings no vuelca el contenido de .env al entorno y google-auth solo lee os.environ.
    """
    s = get_settings()
    for name, value in (("GOOGLE_APPLICATION_CREDENTIALS", s.google_application_credentials),
                        ("GOOGLE_CLOUD_QUOTA_PROJECT", s.google_cloud_quota_project)):
        if value and name not in os.environ:
            os.environ[name] = value


def _init_firebase_app_adc(project_id: str):
    """App de firebase_admin con ADC; verifica que la credencial se pueda obtener y refrescar."""
    import firebase_admin
    from firebase_admin import credentials
    from google.auth.transport.requests import Request

    try:
        return firebase_admin.get_app(FIREBASE_APP_NAME)
    except ValueError:
        pass
    _export_google_env()
    cred = credentials.ApplicationDefault()
    cred.get_credential().refresh(Request())
    try:
        return firebase_admin.initialize_app(cred, {"projectId": project_id}, name=FIREBASE_APP_NAME)
    except ValueError:  # otro hilo la creó entre get_app e initialize_app
        return firebase_admin.get_app(FIREBASE_APP_NAME)


def _short_error(exc: BaseException, with_message: bool = True) -> str:
    text = type(exc).__name__
    if with_message and str(exc):
        text += f": {str(exc)[:300]}"
    return text


class NotificationService:
    def __init__(self, credentials_path: str = "", topic: str = "operadores",
                 use_adc: bool = False, project_id: str = "") -> None:
        self._credentials_path = (credentials_path or "").strip()
        self._use_adc = use_adc
        self._project_id = (project_id or "").strip()
        self._topic = topic
        self._app = None
        self._mode: Literal["real", "simulado"] | None = None

    @property
    def configured(self) -> bool:
        """True si hay archivo de credencial o ADC con proyecto (no implica que inicialice bien)."""
        return (bool(self._credentials_path) and os.path.isfile(self._credentials_path)) or (
            self._use_adc and bool(self._project_id))

    @property
    def cached_mode(self) -> Literal["real", "simulado"] | None:
        return self._mode

    @property
    def mode(self) -> Literal["real", "simulado"]:
        if self._mode is None:
            with _INIT_LOCK:
                if self._mode is None:
                    self._mode = self._resolve_mode()
        return self._mode

    def _resolve_mode(self) -> Literal["real", "simulado"]:
        has_file = bool(self._credentials_path) and os.path.isfile(self._credentials_path)
        has_adc = self._use_adc and bool(self._project_id)
        if not has_file and not has_adc:
            return "simulado"
        try:
            if has_file:
                self._app = _init_firebase_app(self._credentials_path)
            else:
                self._app = _init_firebase_app_adc(self._project_id)
            return "real"
        except Exception as exc:  # no se imprime el contenido de la credencial
            logger.warning(
                "No se pudo inicializar Firebase (%s); notificaciones en modo simulado.",
                type(exc).__name__,
            )
            return "simulado"

    # ------------------------------------------------------------------ log
    def _log(self, db: Session, kind: str, result: str, report_id: uuid.UUID | None = None,
             error_detail: str | None = None) -> None:
        """Inserta la fila en notification_logs y hace commit (sesión recibida)."""
        db.add(NotificationLog(report_id=report_id, kind=kind, mode=self.mode, result=result,
                               error_detail=error_detail))
        db.commit()

    # ------------------------------------------------------------------ API
    def send_test(self, db: Session) -> dict:
        mode = self.mode
        if mode == "simulado":
            result, detail, err = "simulada", SIMULATED_DETAIL, None
        else:
            from firebase_admin import messaging

            try:
                message = messaging.Message(
                    topic=self._topic,
                    notification=messaging.Notification(
                        title=TITLE, body="Notificación de prueba del panel operativo"),
                    data={"kind": "test"},
                )
                message_id = messaging.send(message, app=self._app)
                result, detail, err = "enviada", f"Notificación enviada al tema FCM (id: {message_id}).", None
            except Exception as exc:
                logger.warning("Fallo al enviar notificación de prueba: %s", type(exc).__name__)
                result, detail = "fallida", "No se pudo enviar la notificación; revise los registros del servidor."
                err = _short_error(exc)
        self._log(db, "test", result, error_detail=err)
        return {"mode": mode, "result": result, "detail": detail}

    def subscribe(self, db: Session, token: str) -> bool:
        """Suscribe el token al tema. El token no se guarda ni se registra.

        Devuelve False si FCM rechazó la suscripción. Ojo: `subscribe_to_topic` NO lanza cuando el token
        es rechazado; informa el fallo en `failure_count`/`errors` de la respuesta.
        """
        err = None
        if self.mode == "simulado":
            result = "simulada"
        else:
            from firebase_admin import messaging

            try:
                resp = messaging.subscribe_to_topic([token], self._topic, app=self._app)
                if getattr(resp, "failure_count", 0):
                    reasons = ", ".join(sorted({str(e.reason) for e in resp.errors})) or "desconocido"
                    logger.warning("FCM rechazó la suscripción al tema: %s", reasons)
                    result, err = "fallida", f"TopicManagement: {reasons}"
                else:
                    result = "enviada"
            except Exception as exc:
                logger.warning("Fallo al suscribir token al tema: %s", type(exc).__name__)
                result = "fallida"
                err = _short_error(exc, with_message=False)  # el mensaje podría contener el token
        self._log(db, "subscribe", result, error_detail=err)
        return result != "fallida"

    def notify_high_priority(self, db: Session, report_id: uuid.UUID) -> None:
        """Notifica un reporte prioritario. Nunca lanza.

        Carga útil sin descripción ni datos personales. Inserta su fila en notification_logs y hace
        `db.commit()` sobre la sesión recibida (confirma también cualquier cambio pendiente en ella).
        """
        try:
            err = None
            if self.mode == "simulado":
                result = "simulada"
            else:
                try:
                    from firebase_admin import messaging

                    message = messaging.Message(
                        topic=self._topic,
                        notification=messaging.Notification(
                            title=TITLE, body="Un reporte requiere revisión prioritaria"),
                        data={"report_id": str(report_id), "kind": "high_priority"},
                    )
                    messaging.send(message, app=self._app)
                    result = "enviada"
                except Exception as exc:
                    logger.warning("Fallo al notificar reporte prioritario: %s", type(exc).__name__)
                    result, err = "fallida", _short_error(exc)
            self._log(db, "high_priority", result, report_id=report_id, error_detail=err)
        except Exception as exc:
            logger.warning("No se pudo registrar la notificación prioritaria: %s", type(exc).__name__)
            try:
                db.rollback()
            except Exception:
                pass


@lru_cache
def get_notification_service() -> NotificationService:
    """Singleton construido desde Settings."""
    s = get_settings()
    return NotificationService(s.firebase_credentials_path, s.fcm_topic,
                               s.firebase_use_adc, s.firebase_project_id)


def reset_notification_service() -> None:
    """Limpia el caché del singleton (para pruebas)."""
    get_notification_service.cache_clear()
