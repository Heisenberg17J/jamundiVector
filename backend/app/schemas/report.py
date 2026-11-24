import uuid
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.classification import Classification
from app.schemas.enums import Category, ClassificationStatus, Priority, SourceType, Status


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
