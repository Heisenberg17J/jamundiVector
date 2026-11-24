from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.enums import Priority, Status


class Paginated[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class DashboardSummary(BaseModel):
    total: int
    by_status: dict[Status, int]  # siempre las 5 claves, aunque valgan 0
    by_priority: dict[Priority, int]  # siempre las 3 claves
    pending: int  # nuevo + en_revision
    attended: int  # atendido
    synthetic_count: int
    citizen_count: int
    generated_at: datetime


class HealthResponse(BaseModel):
    api: Literal["ok"] = "ok"
    database: Literal["ok", "error"]
    ollama: Literal["ok", "no_disponible", "deshabilitado"]
    notifications: Literal["real", "simulado"]


class NotificationTestResponse(BaseModel):
    mode: Literal["real", "simulado"]
    result: Literal["enviada", "fallida", "simulada"]
    detail: str


class SubscribeInput(BaseModel):
    token: str = Field(min_length=1)
