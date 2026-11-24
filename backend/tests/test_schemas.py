from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.schemas import CreateReportInput, StatusChangeInput
from app.schemas.enums import CATEGORIES, STATUSES, TRANSITIONS

OK = dict(description="Llantas con agua acumulada", latitude=3.26, longitude=-76.54)


def test_descripcion_se_recorta_y_valida_longitud():
    assert CreateReportInput(**{**OK, "description": "   Llantas con agua   "}).description == "Llantas con agua"
    with pytest.raises(ValidationError):
        CreateReportInput(**{**OK, "description": "   corta   "})
    with pytest.raises(ValidationError):
        CreateReportInput(**{**OK, "description": "x" * 1001})


@pytest.mark.parametrize("lat", [-90.1, 90.1])
def test_latitud_fuera_de_rango(lat):
    with pytest.raises(ValidationError):
        CreateReportInput(**{**OK, "latitude": lat})


@pytest.mark.parametrize("lon", [-180.1, 180.1])
def test_longitud_fuera_de_rango(lon):
    with pytest.raises(ValidationError):
        CreateReportInput(**{**OK, "longitude": lon})


def test_limites_validos():
    CreateReportInput(**{**OK, "latitude": 90, "longitude": -180})


def test_reported_at_sin_zona_se_asume_utc():
    m = CreateReportInput(**{**OK, "reported_at": "2026-01-01T10:00:00"})
    assert m.reported_at.tzinfo is not None and m.reported_at.utcoffset() == timedelta(0)


def test_reported_at_futuro_rechazado_pero_margen_5_min_ok():
    CreateReportInput(**{**OK, "reported_at": datetime.now(UTC) + timedelta(minutes=4)})
    with pytest.raises(ValidationError) as e:
        CreateReportInput(**{**OK, "reported_at": datetime.now(UTC) + timedelta(minutes=10)})
    assert "futuro" in str(e.value)


def test_status_change_defaults_y_limites():
    s = StatusChangeInput(to_status="en_revision")
    assert s.note == "" and s.operator_name == "operador"
    with pytest.raises(ValidationError):
        StatusChangeInput(to_status="en_revision", note="x" * 501)
    with pytest.raises(ValidationError):
        StatusChangeInput(to_status="otro_estado")


def test_enums_y_transiciones():
    assert set(TRANSITIONS) == set(STATUSES)
    assert len(CATEGORIES) == 5
    assert TRANSITIONS["atendido"] == [] and TRANSITIONS["nuevo"] == ["en_revision", "descartado"]
