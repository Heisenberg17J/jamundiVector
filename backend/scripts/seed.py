"""Datos SINTÉTICOS reproducibles (semilla 42) para JamundiEco-Vector.

Uso (desde backend/):
    uv run python -m scripts.seed            # inserta si aún no hay reportes sintéticos
    uv run python -m scripts.seed --reset    # borra solo los sintéticos y los sectores demo y recrea

Todo es ficticio: coordenadas alrededor de un centro configurable (DEMO_CENTER_LAT/LON), sin nombres,
teléfonos ni direcciones. Los textos terminan en "(dato simulado)."
"""
import argparse
import random
import sys
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Classification, Neighborhood, Report
from app.schemas.enums import CATEGORIES, PRIORITIES
from app.services.priority import compute_priority

N_REPORTS = 24
SOURCE_NAME = "Geometría de demostración (ficticia)"
SECTORS = (("Sector Demo A", -0.01, -0.008), ("Sector Demo B", 0.01, 0.008))  # (nombre, dlat, dlon)
STATUS_POOL = ("nuevo", "nuevo", "en_revision", "asignado", "atendido", "descartado")
TEXTS = {
    "recipiente_con_agua": "Recipientes con agua acumulada en un patio (dato simulado).",
    "llantas": "Llantas con agua acumulada detrás de un lote (dato simulado).",
    "residuos": "Residuos y envases que retienen agua de lluvia (dato simulado).",
    "canal_o_charco": "Charco estancado junto a un canal de drenaje (dato simulado).",
    "otro": "Objeto que acumula agua, requiere revisión (dato simulado).",
}


def sector_wkt(center_lat: float, center_lon: float, dlat: float, dlon: float) -> str:
    """Cuadrado de ±0.008° de longitud y ±0.006° de latitud, como en el servidor simulado."""
    w, e = center_lon + dlon - 0.008, center_lon + dlon + 0.008
    s, n = center_lat + dlat - 0.006, center_lat + dlat + 0.006
    return f"POLYGON(({w} {s}, {e} {s}, {e} {n}, {w} {n}, {w} {s}))"


def build_reports(center_lat: float, center_lon: float, now: datetime) -> list[dict]:
    """Genera los 24 reportes de forma determinista (solo reported_at depende de `now`)."""
    rng = random.Random(42)
    out = []
    for i in range(N_REPORTS):
        category = rng.choice(CATEGORIES)
        priority = rng.choice(PRIORITIES)
        cluster = i % 3  # tres focos de concentración ficticios
        status = rng.choice(STATUS_POOL)
        days = rng.randrange(14)
        hours = rng.randrange(24)
        lat = center_lat + (cluster - 1) * 0.01 + (rng.random() - 0.5) * 0.004
        lon = center_lon + (cluster - 1) * 0.008 + (rng.random() - 0.5) * 0.004
        out.append({
            "description": TEXTS[category],
            "category": category,
            "suggested_priority": priority,
            "status": status,
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "reported_at": now - timedelta(days=days, hours=hours),
        })
    return out


def reset(db: Session) -> None:
    """Borra solo reportes sintéticos y sectores demo (cascada a classifications/interventions)."""
    db.execute(delete(Report).where(Report.source_type == "synthetic"))
    db.execute(delete(Neighborhood).where(Neighborhood.is_demo.is_(True)))
    db.flush()


def run_seed(db: Session, do_reset: bool = False, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    if do_reset:
        reset(db)
    elif db.scalar(select(func.count()).select_from(Report).where(Report.source_type == "synthetic")):
        db.rollback()
        return {"skipped": True}

    clat, clon = settings.demo_center_lat, settings.demo_center_lon

    for name, dlat, dlon in SECTORS:
        exists = db.scalar(select(Neighborhood.id).where(Neighborhood.name == name, Neighborhood.is_demo.is_(True)))
        if not exists:
            db.add(Neighborhood(
                name=name, source_name=SOURCE_NAME, is_demo=True,
                geom=func.ST_GeomFromText(sector_wkt(clat, clon, dlat, dlon), 4326),
            ))
    db.flush()

    suggested: dict[uuid.UUID, str] = {}
    classifications = []
    for item in build_reports(clat, clon, now):
        rid = uuid.uuid4()
        suggested[rid] = item["suggested_priority"]
        db.add(Report(
            id=rid, description=item["description"], category=item["category"], status=item["status"],
            classification_status="clasificado", source_type="synthetic",
            reported_at=item["reported_at"], created_at=item["reported_at"],
            geom=func.ST_SetSRID(func.ST_MakePoint(item["longitude"], item["latitude"]), 4326),
        ))
        classifications.append(Classification(
            report_id=rid, model_name="seed-sintetico", category=item["category"],
            factors=["agua acumulada"], suggested_priority=item["suggested_priority"],
            justification="Clasificación sintética para pruebas (dato simulado).",
            is_valid=True, raw_response=None,
        ))
    db.flush()  # sin relationships ORM: primero reportes, luego clasificaciones (FK)
    db.add_all(classifications)
    db.flush()

    # Sector por ST_Within contra los sectores demo.
    db.execute(text("""
        UPDATE reports r SET neighborhood_id = n.id
        FROM neighborhoods n
        WHERE r.source_type = 'synthetic' AND n.is_demo AND ST_Within(r.geom, n.geom)
    """))

    # Vecinos a <= 300 m (geography), sin el propio ni descartados -> prioridad (regla de §4).
    rows = db.execute(text("""
        SELECT r.id, count(o.id) AS vecinos
        FROM reports r
        LEFT JOIN reports o
          ON o.id <> r.id AND o.status <> 'descartado'
         AND ST_DWithin(r.geom::geography, o.geom::geography, 300)
        WHERE r.source_type = 'synthetic'
        GROUP BY r.id
    """)).all()
    for rid, vecinos in rows:
        score, level = compute_priority(suggested[rid], int(vecinos))
        db.execute(
            text("UPDATE reports SET priority_score = :s, priority_level = :l WHERE id = :id"),
            {"s": score, "l": level, "id": rid},
        )
    db.commit()
    return {"skipped": False}


def summary(db: Session) -> str:
    total = db.scalar(select(func.count()).select_from(Report).where(Report.source_type == "synthetic"))
    sectors = db.scalar(select(func.count()).select_from(Neighborhood).where(Neighborhood.is_demo.is_(True)))
    en_sector = db.scalar(
        select(func.count()).select_from(Report)
        .where(Report.source_type == "synthetic", Report.neighborhood_id.is_not(None)))
    by_status = db.execute(
        select(Report.status, func.count()).where(Report.source_type == "synthetic")
        .group_by(Report.status).order_by(Report.status)).all()
    by_level = db.execute(
        select(Report.priority_level, func.count()).where(Report.source_type == "synthetic")
        .group_by(Report.priority_level).order_by(Report.priority_level)).all()
    return (
        f"Reportes sintéticos: {total} ({en_sector} dentro de sectores demo)\n"
        f"Sectores demo: {sectors}\n"
        f"Por estado: {dict(by_status)}\n"
        f"Por prioridad: {dict(by_level)}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Siembra datos sintéticos de JamundiEco-Vector")
    parser.add_argument("--reset", action="store_true",
                        help="borra reportes sintéticos y sectores demo antes de recrear")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    from app.db.session import SessionLocal

    with SessionLocal() as db:
        result = run_seed(db, do_reset=args.reset)
        if result["skipped"]:
            print("Ya existen reportes sintéticos; use --reset para recrearlos.")
        print(summary(db))


if __name__ == "__main__":
    main()
