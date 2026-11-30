import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select

import app.db.session as session_mod
from app.models import Classification, Report
from app.services import classification as cls
from app.services import notifications
from app.services.ollama_client import (
    ClassificationOutput,
    OllamaInvalidOutput,
    OllamaUnavailable,
)
from app.services.priority import count_neighbors


def _report(lat=3.26, lon=-76.54, **kw) -> Report:
    base = dict(
        description="Llantas con agua acumulada en un lote",
        source_type="citizen_report",
        reported_at=datetime.now(UTC),
        geom=func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326),
    )
    base.update(kw)
    return Report(**base)


def _out(priority="media", category="llantas") -> ClassificationOutput:
    return ClassificationOutput(
        category=category, observed_factors=["agua"], suggested_priority=priority, justification="ok"
    )


class FakeClient:
    def __init__(self, result=None, exc=None):
        self.result, self.exc = result, exc
        self.calls = 0

    def classify(self, description):
        self.calls += 1
        if self.exc:
            raise self.exc
        return self.result, '{"raw": true}'


class FakeNotifier:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def notify_high_priority(self, db, report_id):
        self.calls.append(report_id)
        if self.fail:
            raise RuntimeError("fcm caido")


@pytest.fixture
def env(TestSession, monkeypatch):
    monkeypatch.setattr(session_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(cls.settings, "ollama_enabled", True)
    notifier = FakeNotifier()
    monkeypatch.setattr(notifications, "get_notification_service", lambda: notifier)

    def use(client):
        monkeypatch.setattr(cls, "get_ollama_client", lambda: client)
        return client

    return use, notifier, monkeypatch


def _add(db, **kw) -> uuid.UUID:
    r = _report(**kw)
    db.add(r)
    db.commit()
    return r.id


def _state(db, rid):
    db.expire_all()
    r = db.get(Report, rid)
    rows = db.scalars(select(Classification).where(Classification.report_id == rid)).all()
    return r, rows


def test_exito_rellena_categoria_y_prioridad(db, env):
    use, notifier, _ = env
    use(FakeClient(_out("media")))
    rid = _add(db)
    cls.classify_report(rid)
    r, rows = _state(db, rid)
    assert r.classification_status == "clasificado"
    assert r.category == "llantas"
    assert (r.priority_score, r.priority_level) == (55, "media")
    assert len(rows) == 1 and rows[0].is_valid and rows[0].raw_response == '{"raw": true}'
    assert rows[0].factors == ["agua"] and rows[0].suggested_priority == "media"
    assert notifier.calls == []


def test_categoria_existente_se_conserva(db, env):
    use, _, _ = env
    use(FakeClient(_out("baja", category="residuos")))
    rid = _add(db, category="canal_o_charco")
    cls.classify_report(rid)
    r, _ = _state(db, rid)
    assert r.category == "canal_o_charco" and (r.priority_score, r.priority_level) == (25, "baja")


def test_prioridad_con_vecinos(db, env):
    use, _, _ = env
    use(FakeClient(_out("media")))
    rid = _add(db)
    for _i in range(3):
        _add(db, lat=3.2609)  # ~100 m
    cls.classify_report(rid)
    r, _ = _state(db, rid)
    assert (r.priority_score, r.priority_level) == (70, "alta")


def test_salida_invalida(db, env):
    use, notifier, _ = env
    use(FakeClient(exc=OllamaInvalidOutput("mal", raw="basura")))
    rid = _add(db, category=None)
    cls.classify_report(rid)
    r, rows = _state(db, rid)
    assert r.classification_status == "fallida" and r.category is None
    assert (r.priority_score, r.priority_level) == (50, "media")
    assert r.description == "Llantas con agua acumulada en un lote"
    assert len(rows) == 1 and not rows[0].is_valid and rows[0].raw_response == "basura"
    assert notifier.calls == []


def test_raw_se_recorta_a_4000(db, env):
    use, _, _ = env
    use(FakeClient(exc=OllamaInvalidOutput("mal", raw="x" * 9000)))
    rid = _add(db)
    cls.classify_report(rid)
    _, rows = _state(db, rid)
    assert len(rows[0].raw_response) == 4000


def test_ollama_no_disponible(db, env):
    use, _, _ = env
    use(FakeClient(exc=OllamaUnavailable("caido")))
    rid = _add(db)
    cls.classify_report(rid)
    r, rows = _state(db, rid)
    assert r.classification_status == "fallida" and r.priority_score == 50
    assert not rows[0].is_valid and rows[0].raw_response is None


def test_error_inesperado_del_cliente(db, env):
    use, _, _ = env
    use(FakeClient(exc=ZeroDivisionError("x")))
    rid = _add(db)
    cls.classify_report(rid)
    r, rows = _state(db, rid)
    assert r.classification_status == "fallida" and not rows[0].is_valid


def test_deshabilitado_no_llama_a_ollama(db, env):
    use, _, mp = env
    fake = use(FakeClient(_out("alta")))
    mp.setattr(cls.settings, "ollama_enabled", False)
    rid = _add(db)
    cls.classify_report(rid)
    r, rows = _state(db, rid)
    assert fake.calls == 0
    assert r.classification_status == "fallida" and r.priority_score == 50
    assert not rows[0].is_valid and rows[0].justification == "Clasificación automática deshabilitada"
    assert rows[0].model_name == cls.settings.ollama_model


def test_notifica_solo_al_pasar_a_alta(db, env):
    use, notifier, _ = env
    use(FakeClient(_out("alta")))
    rid = _add(db)
    cls.classify_report(rid)
    assert notifier.calls == [rid]
    r, _ = _state(db, rid)
    assert (r.priority_score, r.priority_level) == (85, "alta")


def test_no_notifica_si_ya_era_alta(db, env):
    use, notifier, _ = env
    use(FakeClient(_out("alta")))
    rid = _add(db, priority_level="alta", priority_score=90)
    cls.classify_report(rid)
    assert notifier.calls == []


def test_fallo_de_notificaciones_no_rompe(db, env):
    use, notifier, _ = env
    notifier.fail = True
    use(FakeClient(_out("alta")))
    rid = _add(db)
    cls.classify_report(rid)  # no lanza
    r, rows = _state(db, rid)
    assert notifier.calls == [rid]
    assert r.classification_status == "clasificado" and r.priority_level == "alta" and rows[0].is_valid


def test_servicio_de_notificaciones_no_implementado(db, env):
    use, _, mp = env
    use(FakeClient(_out("alta")))

    def boom():
        raise NotImplementedError

    mp.setattr(notifications, "get_notification_service", boom)
    rid = _add(db)
    cls.classify_report(rid)
    r, _ = _state(db, rid)
    assert r.classification_status == "clasificado"


def test_reporte_inexistente_no_lanza(env):
    use, notifier, _ = env
    fake = use(FakeClient(_out()))
    cls.classify_report(uuid.uuid4())
    assert fake.calls == 0 and notifier.calls == []


def test_fallo_de_bd_no_deja_pendiente(db, env):
    use, _, mp = env
    use(FakeClient(_out()))
    rid = _add(db)

    def boom(*a, **k):
        raise RuntimeError("bd")

    mp.setattr(cls, "count_neighbors", boom)
    cls.classify_report(rid)  # no lanza
    r, rows = _state(db, rid)
    assert r.classification_status == "fallida"
    assert len(rows) == 1 and not rows[0].is_valid


def test_count_neighbors(db):
    rid = _add(db)
    _add(db, lat=3.2609)  # ~100 m
    _add(db, lat=3.2645)  # ~500 m
    _add(db, lat=3.2609, status="descartado")  # excluido
    assert count_neighbors(db, rid) == 1
    assert count_neighbors(db, rid, radius_m=600) == 2
