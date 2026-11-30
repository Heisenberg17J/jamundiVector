"""Aplicación FastAPI de JamundiEco-Vector."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import dashboard, geo, health, notifications, reports
from app.core.config import settings
from app.core.errors import CatchAllMiddleware, register_exception_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    app = FastAPI(
        title="JamundiEco-Vector API",
        description=(
            "Prototipo académico de vigilancia ambiental comunitaria: reportes de posibles "
            "criaderos de mosquitos en Jamundí (Colombia). Los datos de demostración son sintéticos "
            "y las geometrías de sectores son ficticias."
        ),
        version="0.1.0",
    )
    # Orden: lo añadido primero queda por dentro. CatchAll va dentro de CORS para que el 500 lleve CORS.
    app.add_middleware(CatchAllMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    for module in (health, reports, dashboard, geo, notifications):
        app.include_router(module.router, prefix=API_PREFIX)
    return app


app = create_app()
