"""Configuración de la aplicación (variables de entorno / archivo backend/.env)."""
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://jamundi:jamundi_dev@localhost:5433/jamundi"
    test_database_url: str = (
        "postgresql+psycopg://jamundi:jamundi_dev@localhost:5433/jamundi_test"
    )
    # Lista separada por comas en la variable de entorno.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    ollama_enabled: bool = True
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    ollama_timeout_s: float = 60
    # Vacío = modo simulado. Ruta a JSON de cuenta de servicio FUERA del repo.
    firebase_credentials_path: str = ""
    fcm_topic: str = "operadores"
    demo_center_lat: float = 3.26
    demo_center_lon: float = -76.54

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
