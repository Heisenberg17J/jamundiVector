"""Manejadores de errores: 422 con mensajes en español (formato FastAPI) y 500 genérico."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

_FIELD_MESSAGES = {
    ("description", "string_too_short"): "La descripción debe tener entre 10 y 1000 caracteres",
    ("description", "string_too_long"): "La descripción debe tener entre 10 y 1000 caracteres",
    ("latitude", "greater_than_equal"): "Latitud fuera de rango (debe estar entre -90 y 90)",
    ("latitude", "less_than_equal"): "Latitud fuera de rango (debe estar entre -90 y 90)",
    ("longitude", "greater_than_equal"): "Longitud fuera de rango (debe estar entre -180 y 180)",
    ("longitude", "less_than_equal"): "Longitud fuera de rango (debe estar entre -180 y 180)",
}


def _translate(err: dict) -> str:
    etype = err.get("type", "")
    ctx = err.get("ctx") or {}
    loc = err.get("loc") or ()
    field = str(loc[-1]) if loc else ""
    if (field, etype) in _FIELD_MESSAGES:
        return _FIELD_MESSAGES[(field, etype)]
    match etype:
        case "string_too_short":
            return f"Debe tener al menos {ctx.get('min_length')} caracteres"
        case "string_too_long":
            return f"Debe tener como máximo {ctx.get('max_length')} caracteres"
        case "greater_than_equal":
            return f"Debe ser mayor o igual a {ctx.get('ge')}"
        case "less_than_equal":
            return f"Debe ser menor o igual a {ctx.get('le')}"
        case "greater_than":
            return f"Debe ser mayor que {ctx.get('gt')}"
        case "less_than":
            return f"Debe ser menor que {ctx.get('lt')}"
        case "missing":
            return "Campo obligatorio"
        case "literal_error" | "enum":
            expected = str(ctx.get("expected", "")).replace(" or ", ", ")
            return f"Valor no válido; valores permitidos: {expected}"
        case "uuid_parsing":
            return "Identificador (UUID) no válido"
        case "string_type":
            return "Debe ser un texto"
        case "float_type" | "float_parsing" | "int_type" | "int_parsing":
            return "Debe ser un número válido"
        case "bool_type" | "bool_parsing":
            return "Debe ser verdadero o falso"
        case "datetime_type" | "datetime_parsing" | "datetime_from_date_parsing":
            return "Fecha y hora no válidas (use formato ISO 8601)"
        case "json_invalid":
            return "El cuerpo de la petición no es un JSON válido"
        case "value_error":
            msg = str(err.get("msg", ""))
            return msg.removeprefix("Value error, ")
    return str(err.get("msg", "Valor no válido"))


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    detail = [
        {"loc": list(e.get("loc", ())), "msg": _translate(e), "type": e.get("type", "")}
        for e in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Error no controlado en %s %s", request.method, request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(status_code=500, content={"detail": "Error interno del servidor"})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
