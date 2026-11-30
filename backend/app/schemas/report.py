import unicodedata
import uuid
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.classification import Classification
from app.schemas.enums import (
    Category,
    ClassificationStatus,
    Priority,
    SourceType,
    Status,
)

_KEEP = ("\n", "\t")


def clean_text(v):
    """Quita NUL, caracteres de control (salvo salto de línea y tabulación) y sustitutos sueltos.

    PostgreSQL rechaza NUL en `text` (provocaría un 500) y los sustitutos UTF-16 sueltos no se pueden
    codificar en UTF-8.
    """
    if not isinstance(v, str):
        return v
    return "".join(
        ch for ch in v
        if ch in _KEEP or unicodedata.category(ch) not in ("Cc", "Cs")
    )


class Report(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    description: str
    category: Category | None
    status: Status
    classification_status: ClassificationStatus
    priority_score: int = Field(ge=0, le=100)
    priority_level: Priority
    source_type: SourceType
    reported_at: datetime
    created_at: datetime
    latitude: float
    longitude: float
    neighborhood_id: uuid.UUID | None
    classification: Classification | None  # último intento de clasificación
    photo_url: str | None = None  # "/reports/{id}/photo" si hay foto; relativo a la base de la API


class StatusChange(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_status: Status
    to_status: Status
    note: str
    operator_name: str
    created_at: datetime


class ReportDetail(Report):
    history: list[StatusChange]  # más antiguo -> más reciente


class CreateReportInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    description: str = Field(min_length=10, max_length=1000)
    category: Category | None = None
    reported_at: datetime | None = None
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)

    _clean_description = field_validator("description", mode="before")(clean_text)

    @field_validator("reported_at")
    @classmethod
    def _validate_reported_at(cls, v: datetime | None) -> datetime | None:
        if v is None:
            return v
        if v.tzinfo is None:  # sin zona horaria: se asume UTC
            v = v.replace(tzinfo=UTC)
        if v > datetime.now(UTC) + timedelta(minutes=5):
            raise ValueError("La fecha del reporte no puede estar en el futuro")
        return v


class StatusChangeInput(BaseModel):
    to_status: Status
    note: str = Field(default="", max_length=500)
    operator_name: str = Field(default="operador", max_length=80)

    _clean_note = field_validator("note", mode="before")(clean_text)

    @field_validator("operator_name", mode="before")
    @classmethod
    def _clean_operator(cls, v):
        v = clean_text(v)
        if isinstance(v, str) and not v.strip():
            return "operador"
        return v
