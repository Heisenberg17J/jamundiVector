"""Valores permitidos del contrato (docs/api-contract.md §2) y transiciones de estado."""
from typing import Literal, get_args

Status = Literal["nuevo", "en_revision", "asignado", "atendido", "descartado"]
Priority = Literal["baja", "media", "alta"]
SourceType = Literal["synthetic", "citizen_report"]
Category = Literal["recipiente_con_agua", "llantas", "residuos", "canal_o_charco", "otro"]
ClassificationStatus = Literal["pendiente", "clasificado", "fallida"]

STATUSES: tuple[str, ...] = get_args(Status)
PRIORITIES: tuple[str, ...] = get_args(Priority)
SOURCE_TYPES: tuple[str, ...] = get_args(SourceType)
CATEGORIES: tuple[str, ...] = get_args(Category)
CLASSIFICATION_STATUSES: tuple[str, ...] = get_args(ClassificationStatus)

# Transiciones permitidas; cualquier otra -> 409.
TRANSITIONS: dict[str, list[str]] = {
    "nuevo": ["en_revision", "descartado"],
    "en_revision": ["asignado", "descartado"],
    "asignado": ["atendido", "en_revision"],
    "atendido": [],
    "descartado": [],
}
