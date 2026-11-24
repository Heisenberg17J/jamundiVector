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
    assert client.post(f"{API}/subscribe", json={"token": "tok-secret-123"}).status_code == 204
    log = _logs(db)[0]
    assert log.result == "fallida" and "tok-secret-123" not in (log.error_detail or "")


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
