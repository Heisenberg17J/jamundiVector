"""Servicio de reportes: consultas, filtros, transiciones, geojson, nearby, dashboard.

Los routers solo invocan estas funciones. Decisiones:
- `classification` en un Report es el ÚLTIMO intento (created_at DESC). Si ese intento tiene campos
  nulos o no permitidos (intento fallido), se devuelve con is_valid=false y valores seguros
  (category "otro", observed_factors [], suggested_priority "media", justificación genérica).
  Es null solo si el reporte no tiene ningún intento.
- Las clasificaciones de una página se cargan con UNA consulta (DISTINCT ON report_id): sin N+1.
- Sin relationship() ORM: se hace flush/commit del reporte antes de insertar hijos.
"""
import json
import uuid
from datetime import UTC, datetime

from geoalchemy2 import Geography
from sqlalchemy import Select, cast, func, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, aliased

from app.models import Classification, Intervention, Neighborhood, Report, ReportPhoto
from app.schemas.enums import CATEGORIES, PRIORITIES, STATUSES, TRANSITIONS
from app.schemas.report import CreateReportInput

MAX_LIMIT = 200
MAX_GEOJSON = 5000
MAX_OFFSET = 2**63 - 1
FALLBACK_JUSTIFICATION = "Clasificación automática no disponible; requiere revisión manual."


class ReportNotFound(Exception):
    pass


class TransitionNotAllowed(Exception):
    def __init__(self, from_status: str, to_status: str):
        self.from_status, self.to_status = from_status, to_status
        super().__init__(f"Transición no permitida: {from_status} -> {to_status}")


class NotSynthetic(Exception):
    pass


def parse_id(raw: str) -> uuid.UUID:
    """Convierte el id de la URL; un texto que no es UUID equivale a 'no existe'."""
    try:
        return uuid.UUID(raw)
    except (ValueError, AttributeError, TypeError):
        raise ReportNotFound() from None


# ---------------------------------------------------------------- lectura

def _report_cols():
    return (
        Report.id, Report.description, Report.category, Report.status, Report.classification_status,
        Report.priority_score, Report.priority_level, Report.source_type, Report.reported_at,
        Report.created_at, func.ST_Y(Report.geom).label("latitude"),
        func.ST_X(Report.geom).label("longitude"), Report.neighborhood_id,
    )


def _classification_dict(row: Classification | None) -> dict | None:
    if row is None:
        return None
    complete = (
        row.category in CATEGORIES and row.suggested_priority in PRIORITIES
        and bool(row.justification) and isinstance(row.factors, list)
    )
    if not complete:
        return {
            "category": "otro", "observed_factors": [], "suggested_priority": "media",
            "justification": FALLBACK_JUSTIFICATION, "is_valid": False,
        }
    return {
        "category": row.category,
        "observed_factors": [str(f) for f in row.factors],
        "suggested_priority": row.suggested_priority,
        "justification": row.justification,
        "is_valid": row.is_valid,
    }


def _latest_classifications(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, Classification]:
    if not ids:
        return {}
    rows = db.execute(
        select(Classification)
        .ext(distinct_on(Classification.report_id))
        .where(Classification.report_id.in_(ids))
        .order_by(Classification.report_id, Classification.created_at.desc())
    ).scalars()
    return {c.report_id: c for c in rows}


def _hydrate(db: Session, rows) -> list[dict]:
    rows = list(rows)
    ids = [r.id for r in rows]
    cls = _latest_classifications(db, ids)
    with_photo = set(db.scalars(
        select(ReportPhoto.report_id).where(ReportPhoto.report_id.in_(ids)))) if ids else set()
    out = []
    for r in rows:
        d = dict(r._mapping)
        d["classification"] = _classification_dict(cls.get(r.id))
        d["photo_url"] = f"/reports/{r.id}/photo" if r.id in with_photo else None
        out.append(d)
    return out


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _apply_filters(stmt: Select, *, status=None, priority_level=None, source_type=None,
                   category=None, date_from=None, date_to=None) -> Select:
    if status:
        stmt = stmt.where(Report.status == status)
    if priority_level:
        stmt = stmt.where(Report.priority_level == priority_level)
    if source_type:
        stmt = stmt.where(Report.source_type == source_type)
    if category:
        stmt = stmt.where(Report.category == category)
    if date_from:
        stmt = stmt.where(Report.reported_at >= _aware(date_from))
    if date_to:
        stmt = stmt.where(Report.reported_at <= _aware(date_to))
    return stmt


def list_reports(db: Session, *, limit: int = 50, offset: int = 0, **filters) -> dict:
    limit = min(limit, MAX_LIMIT)  # recorte a 200, como el servidor simulado
    offset = min(offset, MAX_OFFSET)  # más allá de bigint de PostgreSQL daría 500
    total = db.scalar(_apply_filters(select(func.count()).select_from(Report), **filters))
    stmt = _apply_filters(select(*_report_cols()), **filters).order_by(
        Report.created_at.desc(), Report.id).limit(limit).offset(offset)
    items = _hydrate(db, db.execute(stmt).all())
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def get_report(db: Session, report_id: uuid.UUID) -> dict:
    row = db.execute(select(*_report_cols()).where(Report.id == report_id)).one_or_none()
    if row is None:
        raise ReportNotFound()
    return _hydrate(db, [row])[0]


def get_report_detail(db: Session, report_id: uuid.UUID) -> dict:
    d = get_report(db, report_id)
    history = db.execute(
        select(Intervention.from_status, Intervention.to_status, Intervention.note,
               Intervention.operator_name, Intervention.created_at)
        .where(Intervention.report_id == report_id)
        .order_by(Intervention.created_at, Intervention.id)
    ).all()
    d["history"] = [dict(h._mapping) for h in history]
    return d


# ---------------------------------------------------------------- escritura

def create_report(db: Session, data: CreateReportInput) -> dict:
    point = func.ST_SetSRID(func.ST_MakePoint(data.longitude, data.latitude), 4326)
    neighborhood_id = db.scalar(
        select(Neighborhood.id).where(func.ST_Within(point, Neighborhood.geom))
        .order_by(Neighborhood.name).limit(1))
    report = Report(
        description=data.description, category=data.category, status="nuevo",
        classification_status="pendiente", priority_score=50, priority_level="media",
        source_type="citizen_report", reported_at=data.reported_at or datetime.now(UTC),
        geom=point, neighborhood_id=neighborhood_id,
    )
    db.add(report)
    db.commit()
    return get_report(db, report.id)


def change_status(db: Session, report_id: uuid.UUID, to_status: str, note: str,
                  operator_name: str) -> dict:
    current = db.scalar(select(Report.status).where(Report.id == report_id).with_for_update())
    if current is None:
        db.rollback()
        raise ReportNotFound()
    if to_status not in TRANSITIONS.get(current, []):
        db.rollback()
        raise TransitionNotAllowed(current, to_status)
    db.execute(update(Report).where(Report.id == report_id)
               .values(status=to_status, updated_at=func.now()))
    db.add(Intervention(report_id=report_id, from_status=current, to_status=to_status,
                        note=note, operator_name=operator_name))
    db.commit()
    return get_report_detail(db, report_id)


def mark_pending(db: Session, report_id: uuid.UUID) -> dict:
    res = db.execute(update(Report).where(Report.id == report_id)
                     .values(classification_status="pendiente", updated_at=func.now()))
    if res.rowcount == 0:
        db.rollback()
        raise ReportNotFound()
    db.commit()
    return get_report(db, report_id)


def delete_report(db: Session, report_id: uuid.UUID) -> None:
    source = db.scalar(select(Report.source_type).where(Report.id == report_id).with_for_update())
    if source is None:
        db.rollback()
        raise ReportNotFound()
    if source != "synthetic":
        db.rollback()
        raise NotSynthetic()
    db.delete(db.get(Report, report_id))
    db.commit()
    from app.services import photos  # import local: photos importa este módulo
    photos.delete_photo_file(report_id)


# ---------------------------------------------------------------- geo

def reports_geojson(db: Session, **filters) -> dict:
    stmt = _apply_filters(
        select(Report.id, Report.status, Report.priority_level, Report.source_type, Report.category,
               Report.description, Report.reported_at, func.ST_Y(Report.geom).label("lat"),
               func.ST_X(Report.geom).label("lon")), **filters,
    ).order_by(Report.created_at.desc(), Report.id).limit(MAX_GEOJSON)
    features = [{
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [r.lon, r.lat]},
        "properties": {"id": str(r.id), "status": r.status, "priority_level": r.priority_level,
                       "source_type": r.source_type, "category": r.category,
                       "description": r.description, "reported_at": r.reported_at.isoformat()},
    } for r in db.execute(stmt).all()]
    return {"type": "FeatureCollection", "features": features}


def nearby_reports(db: Session, report_id: uuid.UUID, radius_m: int) -> list[dict]:
    if db.scalar(select(Report.id).where(Report.id == report_id)) is None:
        raise ReportNotFound()
    ref = aliased(Report)
    ref_g = select(cast(ref.geom, Geography)).where(ref.id == report_id).scalar_subquery()
    this_g = cast(Report.geom, Geography)
    stmt = (select(*_report_cols())
            .where(Report.id != report_id, func.ST_DWithin(this_g, ref_g, radius_m))
            .order_by(func.ST_Distance(this_g, ref_g), Report.id))
    return _hydrate(db, db.execute(stmt).all())


def neighborhoods_geojson(db: Session) -> dict:
    rows = db.execute(
        select(Neighborhood.id, Neighborhood.name, Neighborhood.is_demo, Neighborhood.source_name,
               func.ST_AsGeoJSON(Neighborhood.geom).label("g")).order_by(Neighborhood.name)
    ).all()
    return {"type": "FeatureCollection", "features": [{
        "type": "Feature", "geometry": json.loads(r.g),
        "properties": {"id": str(r.id), "name": r.name, "is_demo": r.is_demo,
                       "source_name": r.source_name},
    } for r in rows]}


# ---------------------------------------------------------------- dashboard

def dashboard_summary(db: Session) -> dict:
    cols = [func.count().label("total")]
    cols += [func.count().filter(Report.status == s).label(f"s_{s}") for s in STATUSES]
    cols += [func.count().filter(Report.priority_level == p).label(f"p_{p}") for p in PRIORITIES]
    cols += [func.count().filter(Report.source_type == "synthetic").label("synthetic"),
             func.count().filter(Report.source_type == "citizen_report").label("citizen")]
    r = db.execute(select(*cols).select_from(Report)).one()
    by_status = {s: getattr(r, f"s_{s}") for s in STATUSES}
    return {
        "total": r.total,
        "by_status": by_status,
        "by_priority": {p: getattr(r, f"p_{p}") for p in PRIORITIES},
        "pending": by_status["nuevo"] + by_status["en_revision"],
        "attended": by_status["atendido"],
        "synthetic_count": r.synthetic,
        "citizen_count": r.citizen,
        "generated_at": datetime.now(UTC),
    }
