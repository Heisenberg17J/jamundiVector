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
    # Alternativa sin archivo de clave: Application Default Credentials (gcloud auth application-default login).
    firebase_use_adc: bool = False
    firebase_project_id: str = ""
    # Variables estándar de google-auth. pydantic-settings NO exporta al entorno lo leído de .env, y
    # google-auth solo mira os.environ; por eso se declaran aquí y el servicio las exporta si faltan.
    google_application_credentials: str = ""
    google_cloud_quota_project: str = ""
    fcm_topic: str = "operadores"
    # Carpeta de fotos de reportes (ruta absoluta; por defecto backend/uploads).
    upload_dir: Path = BACKEND_DIR / "uploads"
    max_photo_mb: int = 5
    demo_center_lat: float = 3.26
    demo_center_lon: float = -76.54

    @field_validator("upload_dir", mode="after")
    @classmethod
    def _abs_upload_dir(cls, v: Path) -> Path:
        return (v if v.is_absolute() else BACKEND_DIR / v).resolve()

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
