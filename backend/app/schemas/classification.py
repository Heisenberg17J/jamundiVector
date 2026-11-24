from pydantic import BaseModel

from app.schemas.enums import Category, Priority


class Classification(BaseModel):
    category: Category
    observed_factors: list[str]  # 0..5 elementos, cada uno <= 60 caracteres
    suggested_priority: Priority
    justification: str  # <= 300 caracteres
    is_valid: bool  # false = la salida del modelo no pasó validación
