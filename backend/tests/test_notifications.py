"""Pruebas del adaptador de notificaciones (modo simulado y real con mocks)."""
import uuid

import pytest
from firebase_admin import messaging
from sqlalchemy import select

import app.services.notifications as notif
from app.main import app
from app.models.notification_log import NotificationLog
from app.services.notifications import (
    NotificationService,
    get_notification_service,
    reset_notification_service,
)

API = "/api/v1/notifications"


def _logs(db):
    db.expire_all()
    return list(db.scalars(select(NotificationLog).order_by(NotificationLog.created_at)))


@pytest.fixture
def fake_cred(tmp_path):
    p = tmp_path / "fake-credential.json"
    p.write_text("{}")
    return str(p)


@pytest.fixture
def real_service(fake_cred, monkeypatch):
    monkeypatch.setattr(notif, "_init_firebase_app", lambda path: object())
    return NotificationService(fake_cred, "operadores")


@pytest.fixture
def use_service(client):
    def _use(service):
        app.dependency_overrides[get_notification_service] = lambda: service
    yield _use
    app.dependency_overrides.pop(get_notification_service, None)


# ---------------------------------------------------------------- simulado
def test_test_simulado(client, db, use_service):
    use_service(NotificationService("", "operadores"))
    r = client.post(f"{API}/test")
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "simulado" and body["result"] == "simulada"
    assert "simulada" in body["detail"]
    logs = _logs(db)
    assert len(logs) == 1
    assert (logs[0].kind, logs[0].mode, logs[0].result) == ("test", "simulado", "simulada")


def test_subscribe_simulado(client, db, use_service):
    use_service(NotificationService("", "operadores"))
    r = client.post(f"{API}/subscribe", json={"token": "abc123secrettoken"})
    assert r.status_code == 204
    logs = _logs(db)
    assert len(logs) == 1 and logs[0].kind == "subscribe" and logs[0].result == "simulada"
    assert "secrettoken" not in (logs[0].error_detail or "")


@pytest.mark.parametrize("body", [{}, {"token": ""}])
def test_subscribe_invalido(client, use_service, body):
    use_service(NotificationService("", "operadores"))
    r = client.post(f"{API}/subscribe", json=body)
    assert r.status_code == 422
    assert ["body", "token"] in [d["loc"] for d in r.json()["detail"]]


def test_credencial_inexistente_es_simulado(tmp_path):
    svc = NotificationService(str(tmp_path / "no-existe.json"), "operadores")
    assert svc.mode == "simulado"


def test_init_falla_es_simulado(fake_cred, monkeypatch):
    def boom(path):
        raise ValueError("credencial invalida")

    monkeypatch.setattr(notif, "_init_firebase_app", boom)
    assert NotificationService(fake_cred, "operadores").mode == "simulado"


def test_singleton_y_reset(monkeypatch):
    reset_notification_service()
    a = get_notification_service()
    assert a is get_notification_service()
    reset_notification_service()
    assert get_notification_service() is not a
    reset_notification_service()


# ---------------------------------------------------------------- real
def test_test_real_ok(client, db, use_service, real_service, monkeypatch):
    sent = []

    def fake_send(message, **kw):
        sent.append(message)
        return "projects/x/messages/42"

    monkeypatch.setattr(messaging, "send", fake_send)
    use_service(real_service)
    r = client.post(f"{API}/test")
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "real" and body["result"] == "enviada"
    assert "projects/x/messages/42" in body["detail"]
    assert sent[0].topic == "operadores" and sent[0].data == {"kind": "test"}
    assert _logs(db)[0].result == "enviada"


def test_test_real_falla(client, db, use_service, real_service, monkeypatch):
    def fake_send(message, **kw):
        raise RuntimeError("boom con detalle interno")

    monkeypatch.setattr(messaging, "send", fake_send)
    use_service(real_service)
    r = client.post(f"{API}/test")
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "real" and body["result"] == "fallida"
    assert "boom" not in body["detail"] and "Traceback" not in r.text
    logs = _logs(db)
    assert logs[0].result == "fallida" and "boom" in logs[0].error_detail


def test_subscribe_real(client, db, use_service, real_service, monkeypatch):
    calls = []
    monkeypatch.setattr(messaging, "subscribe_to_topic",
                        lambda tokens, topic, **kw: calls.append((tokens, topic)))
    use_service(real_service)
    assert client.post(f"{API}/subscribe", json={"token": "tok-xyz"}).status_code == 204
    assert calls == [(["tok-xyz"], "operadores")]
    log = _logs(db)[0]
    assert (log.mode, log.result) == ("real", "enviada")


def test_subscribe_real_falla_no_filtra_token(client, db, use_service, real_service, monkeypatch):
    def fail(tokens, topic, **kw):
        raise RuntimeError(f"token invalido {tokens[0]}")

    monkeypatch.setattr(messaging, "subscribe_to_topic", fail)
    use_service(real_service)
    r = client.post(f"{API}/subscribe", json={"token": "tok-secret-123"})
    assert r.status_code == 502 and "tok-secret-123" not in r.text
    log = _logs(db)[0]
    assert log.result == "fallida" and "tok-secret-123" not in (log.error_detail or "")


def test_subscribe_real_rechazado_por_fcm_no_es_exito(client, db, use_service, real_service, monkeypatch):
    """subscribe_to_topic no lanza: informa el rechazo en failure_count/errors."""
    from types import SimpleNamespace
    resp = SimpleNamespace(success_count=0, failure_count=1, errors=[SimpleNamespace(reason="INVALID_ARGUMENT")])
    monkeypatch.setattr(messaging, "subscribe_to_topic", lambda tokens, topic, **kw: resp)
    use_service(real_service)
    r = client.post(f"{API}/subscribe", json={"token": "tok-rechazado-999"})
    assert r.status_code == 502
    log = _logs(db)[0]
    assert log.result == "fallida" and log.error_detail == "TopicManagement: INVALID_ARGUMENT"
    assert "tok-rechazado-999" not in log.error_detail


# ---------------------------------------------------------------- high priority
def _make_report(db):
    from datetime import UTC, datetime

    from sqlalchemy import func

    from app.models import Report

    r = Report(description="Descripcion privada del ciudadano", source_type="citizen_report",
               reported_at=datetime.now(UTC),
               geom=func.ST_SetSRID(func.ST_MakePoint(-76.54, 3.26), 4326))
    db.add(r)
    db.commit()
    return r.id


def test_high_priority_payload_sin_descripcion_y_log(db, real_service, monkeypatch):
    sent = []
    monkeypatch.setattr(messaging, "send", lambda m, **kw: sent.append(m) or "id1")
    rid = _make_report(db)
    real_service.notify_high_priority(db, rid)
    msg = sent[0]
    assert msg.notification.title == "JamundiEco-Vector"
    assert msg.notification.body == "Un reporte requiere revisión prioritaria"
    assert msg.data == {"report_id": str(rid), "kind": "high_priority"}
    assert "privada" not in repr(msg)
    log = _logs(db)[0]
    assert (log.kind, log.report_id, log.result, log.mode) == ("high_priority", rid, "enviada", "real")


def test_high_priority_simulado_registra_con_report_id(db):
    rid = _make_report(db)
    NotificationService("", "operadores").notify_high_priority(db, rid)
    log = _logs(db)[0]
    assert (log.report_id, log.result, log.mode) == (rid, "simulada", "simulado")


def test_high_priority_nunca_lanza_si_send_falla(db, real_service, monkeypatch):
    def fail(m, **kw):
        raise RuntimeError("fcm caido")

    monkeypatch.setattr(messaging, "send", fail)
    real_service.notify_high_priority(db, uuid.uuid4())  # no lanza


def test_high_priority_nunca_lanza_si_bd_falla(real_service, monkeypatch):
    monkeypatch.setattr(messaging, "send", lambda m, **kw: "id")

    class BrokenDb:
        def add(self, *a):
            raise RuntimeError("bd caida")

        def commit(self):
            raise RuntimeError("bd caida")

        def rollback(self):
            raise RuntimeError("bd caida")

    real_service.notify_high_priority(BrokenDb(), uuid.uuid4())  # no lanza


# ---------------------------------------------------------------- ADC
@pytest.fixture
def adc_mocks(monkeypatch):
    """Simula firebase_admin con ADC: devuelve (calls, cred_mock)."""
    from unittest.mock import MagicMock

    import firebase_admin
    from firebase_admin import credentials

    cred = MagicMock()
    calls = {"init": []}

    def fake_init(c, options=None, name=None):
        calls["init"].append((c, options, name))
        return object()

    def no_app(name):
        raise ValueError("no existe")

    monkeypatch.setattr(credentials, "ApplicationDefault", lambda: cred)
    monkeypatch.setattr(firebase_admin, "initialize_app", fake_init)
    monkeypatch.setattr(firebase_admin, "get_app", no_app)
    return calls, cred


def test_adc_con_proyecto_es_real_y_envia(db, adc_mocks, monkeypatch):
    calls, cred = adc_mocks
    monkeypatch.setattr(messaging, "send", lambda m, **kw: "projects/p/messages/1")
    svc = NotificationService("", "operadores", use_adc=True, project_id="mi-proyecto")
    out = svc.send_test(db)
    assert out["mode"] == "real" and out["result"] == "enviada"
    assert calls["init"][0][1] == {"projectId": "mi-proyecto"}
    assert calls["init"][0][2] == notif.FIREBASE_APP_NAME
    cred.get_credential.return_value.refresh.assert_called_once()


def test_adc_sin_proyecto_es_simulado(adc_mocks):
    calls, _ = adc_mocks
    assert NotificationService("", "operadores", use_adc=True, project_id="").mode == "simulado"
    assert calls["init"] == []


def test_adc_desactivado_es_simulado(adc_mocks):
    assert NotificationService("", "operadores", use_adc=False, project_id="p").mode == "simulado"


def test_adc_refresh_falla_es_simulado(adc_mocks, caplog):
    calls, cred = adc_mocks
    cred.get_credential.return_value.refresh.side_effect = RuntimeError("token-secreto-xyz")
    svc = NotificationService("", "operadores", use_adc=True, project_id="p")
    assert svc.mode == "simulado"
    assert calls["init"] == []
    assert "token-secreto-xyz" not in caplog.text and "RuntimeError" in caplog.text


def test_archivo_tiene_prioridad_sobre_adc(fake_cred, adc_mocks, monkeypatch):
    used = []
    monkeypatch.setattr(notif, "_init_firebase_app", lambda path: used.append(path) or object())
    svc = NotificationService(fake_cred, "operadores", use_adc=True, project_id="p")
    assert svc.mode == "real"
    assert used == [fake_cred] and adc_mocks[0]["init"] == []


def test_exporta_variables_google_solo_si_no_existen(monkeypatch):
    from app.core.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "google_application_credentials", "/ruta/adc.json")
    monkeypatch.setattr(s, "google_cloud_quota_project", "proyecto-cuota")
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    monkeypatch.setenv("GOOGLE_CLOUD_QUOTA_PROJECT", "ya-definido")
    notif._export_google_env()
    import os

    assert os.environ["GOOGLE_APPLICATION_CREDENTIALS"] == "/ruta/adc.json"
    assert os.environ["GOOGLE_CLOUD_QUOTA_PROJECT"] == "ya-definido"
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)


def test_exporta_no_define_si_valor_vacio(monkeypatch):
    import os

    from app.core.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "google_application_credentials", "")
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    notif._export_google_env()
    assert "GOOGLE_APPLICATION_CREDENTIALS" not in os.environ
