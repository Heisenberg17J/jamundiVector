"""Foto opcional del reporte: validación, re-codificación a WebP sin metadatos y almacenamiento.

Privacidad: la imagen se reconstruye píxel a píxel (sin EXIF, GPS ni perfil ICC) y el nombre de archivo
es siempre "{report_id}.webp", nunca el que envía el usuario.
"""
import io
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Report, ReportPhoto

MAX_PIXELS = 40_000_000
MAX_SIDE = 1600
WEBP_QUALITY = 82
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_FORMATS = {"JPEG", "MPO", "PNG", "WEBP"}  # MPO = JPEG multi-imagen de algunos móviles

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class PhotoInvalid(Exception):
    """La imagen no cumple las reglas; el mensaje (en español) llega al cliente en un 422."""


class PhotoReportNotFound(Exception):
    pass


def _file_path(report_id: uuid.UUID) -> Path:
    return settings.upload_dir / f"{report_id}.webp"


def _read_limited(upload: UploadFile) -> bytes:
    limit = settings.max_photo_mb * 1024 * 1024
    data = upload.file.read(limit + 1)
    if len(data) > limit:
        raise PhotoInvalid(f"La foto supera el tamaño máximo de {settings.max_photo_mb} MB")
    if not data:
        raise PhotoInvalid("El archivo está vacío")
    return data


def _process(data: bytes) -> tuple[bytes, int, int]:
    try:
        probe = Image.open(io.BytesIO(data))
        if probe.format not in ALLOWED_FORMATS:
            raise PhotoInvalid("Formato de imagen no permitido; use JPEG, PNG o WebP")
        if probe.width * probe.height > MAX_PIXELS:
            raise PhotoInvalid("La imagen tiene demasiados píxeles")
        probe.verify()
        img = Image.open(io.BytesIO(data))  # verify() deja el objeto inutilizable: se reabre
        img.load()
    except PhotoInvalid:
        raise
    except Image.DecompressionBombError:
        raise PhotoInvalid("La imagen tiene demasiados píxeles") from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise PhotoInvalid("El archivo no es una imagen válida (use JPEG, PNG o WebP)") from None

    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        base = Image.new("RGB", rgba.size, (255, 255, 255))
        base.paste(rgba, mask=rgba.getchannel("A"))
        img = base
    else:
        img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    # Imagen nueva a partir de los píxeles: no hereda info (EXIF, ICC, comentarios).
    clean = Image.frombytes("RGB", img.size, img.tobytes())
    out = io.BytesIO()
    clean.save(out, format="WEBP", quality=WEBP_QUALITY, exif=b"", icc_profile=None)
    return out.getvalue(), clean.width, clean.height


def _atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def save_photo(db: Session, report_id: uuid.UUID, upload: UploadFile) -> dict:
    """Valida, re-codifica y guarda la foto (reemplaza la anterior). Devuelve el reporte serializado."""
    from app.services import reports as reports_svc

    if db.scalar(select(Report.id).where(Report.id == report_id)) is None:
        raise PhotoReportNotFound()
    if (upload.content_type or "").lower() not in ALLOWED_TYPES:
        raise PhotoInvalid("Tipo de archivo no permitido; use JPEG, PNG o WebP")
    content, width, height = _process(_read_limited(upload))
    _atomic_write(_file_path(report_id), content)
    values = dict(file_name=f"{report_id}.webp", content_type="image/webp",
                  size_bytes=len(content), width=width, height=height)
    stmt = insert(ReportPhoto).values(report_id=report_id, **values)
    db.execute(stmt.on_conflict_do_update(index_elements=[ReportPhoto.report_id], set_=values))
    db.commit()
    return reports_svc.get_report(db, report_id)


def photo_path(db: Session, report_id: uuid.UUID) -> Path | None:
    """Ruta del archivo si el reporte tiene foto (fila y archivo presentes); si no, None."""
    name = db.scalar(select(ReportPhoto.file_name).where(ReportPhoto.report_id == report_id))
    if name is None:
        return None
    path = settings.upload_dir / Path(name).name
    return path if path.is_file() else None


def delete_photo_file(report_id: uuid.UUID) -> None:
    try:
        _file_path(report_id).unlink(missing_ok=True)
    except OSError:
        pass
