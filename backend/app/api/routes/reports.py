"""Rutas de reportes. Delgadas: la lógica está en app.services.reports."""
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import (
    CreateReportInput,
    Paginated,
    Report,
    ReportDetail,
    StatusChangeInput,
)
from app.schemas.enums import Category, Priority, SourceType, Status
from app.services import classification, photos
from app.services import reports as svc

router = APIRouter(tags=["reports"])

NOT_FOUND = "Reporte no encontrado"
DbDep = Annotated[Session, Depends(get_db)]


class _Filters:
    """Filtros comunes de lista y geojson (valores inválidos -> 422)."""

    def __init__(
        self,
        status: Status | None = None,
        priority_level: Priority | None = None,
        source_type: SourceType | None = None,
        category: Category | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ):
        self.as_dict = dict(status=status, priority_level=priority_level, source_type=source_type,
                            category=category, date_from=date_from, date_to=date_to)


FiltersDep = Annotated[_Filters, Depends()]


def _id(raw: str) -> uuid.UUID:
    try:
        return svc.parse_id(raw)
    except svc.ReportNotFound:
        raise HTTPException(404, NOT_FOUND) from None


@router.post("/reports", response_model=Report, status_code=201)
def create_report(data: CreateReportInput, background_tasks: BackgroundTasks, db: DbDep):
    report = svc.create_report(db, data)
    background_tasks.add_task(classification.classify_report, report["id"])
    return report


@router.get("/reports", response_model=Paginated[Report])
def list_reports(
    db: DbDep, filters: FiltersDep,
    limit: Annotated[int, Query(ge=1, description="Máximo 200; valores mayores se recortan a 200")] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return svc.list_reports(db, limit=limit, offset=offset, **filters.as_dict)


# Debe ir ANTES de /reports/{report_id}
@router.get("/reports/geojson")
def reports_geojson(db: DbDep, filters: FiltersDep):
    return svc.reports_geojson(db, **filters.as_dict)


@router.get("/reports/{report_id}", response_model=ReportDetail)
def get_report(report_id: str, db: DbDep):
    try:
        return svc.get_report_detail(db, _id(report_id))
    except svc.ReportNotFound:
        raise HTTPException(404, NOT_FOUND) from None


@router.patch("/reports/{report_id}/status", response_model=ReportDetail)
def change_status(report_id: str, body: StatusChangeInput, db: DbDep):
    rid = _id(report_id)
    try:
        return svc.change_status(db, rid, body.to_status, body.note, body.operator_name)
    except svc.ReportNotFound:
        raise HTTPException(404, NOT_FOUND) from None
    except svc.TransitionNotAllowed as e:
        raise HTTPException(409, str(e)) from None


@router.post("/reports/{report_id}/classify", response_model=Report, status_code=202)
def classify(report_id: str, background_tasks: BackgroundTasks, db: DbDep):
    rid = _id(report_id)
    try:
        report = svc.mark_pending(db, rid)
    except svc.ReportNotFound:
        raise HTTPException(404, NOT_FOUND) from None
    background_tasks.add_task(classification.classify_report, rid)
    return report


@router.delete("/reports/{report_id}", status_code=204)
def delete_report(report_id: str, db: DbDep):
    rid = _id(report_id)
    try:
        svc.delete_report(db, rid)
    except svc.ReportNotFound:
        raise HTTPException(404, NOT_FOUND) from None
    except svc.NotSynthetic:
        raise HTTPException(409, "Solo se pueden eliminar reportes sintéticos") from None
    return Response(status_code=204)


@router.get("/reports/{report_id}/nearby", response_model=list[Report])
def nearby(report_id: str, db: DbDep, radius_m: Annotated[int, Query(ge=1, le=5000)] = 300):
    try:
        return svc.nearby_reports(db, _id(report_id), radius_m)
    except svc.ReportNotFound:
        raise HTTPException(404, NOT_FOUND) from None


@router.post("/reports/{report_id}/photo", response_model=Report, status_code=201)
def upload_photo(report_id: str, file: UploadFile, db: DbDep):
    rid = _id(report_id)
    try:
        return photos.save_photo(db, rid, file)
    except photos.PhotoReportNotFound:
        raise HTTPException(404, NOT_FOUND) from None
    except photos.PhotoInvalid as e:
        raise RequestValidationError(
            [{"loc": ("body", "file"), "msg": str(e), "type": "value_error"}]) from None


@router.get("/reports/{report_id}/photo")
def get_photo(report_id: str, db: DbDep):
    path = photos.photo_path(db, _id(report_id))
    if path is None:
        raise HTTPException(404, "Foto no encontrada")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "no-cache"})
