"""Datos SINTÉTICOS reproducibles (semilla 42) para JamundiEco-Vector.

Uso (desde backend/):
    uv run python -m scripts.seed            # inserta si aún no hay reportes sintéticos
    uv run python -m scripts.seed --reset    # borra solo los sintéticos y los sectores demo y recrea

Todo es ficticio: coordenadas alrededor de un centro configurable (DEMO_CENTER_LAT/LON), sin nombres,
teléfonos ni direcciones. Se identifican con source_type="synthetic".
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
SECTORS = (("Zona A", -0.01, -0.008), ("Zona B", 0.01, 0.008))  # (nombre, dlat, dlon)
STATUS_POOL = ("nuevo", "nuevo", "en_revision", "asignado", "atendido", "descartado")
# Textos de demostración: variados y realistas, sin nombres, teléfonos ni direcciones exactas.
# Su origen sintético se identifica con source_type='synthetic' (ver docs/data-provenance.md).
TEXTS = {
    "recipiente_con_agua": (
        "Varios baldes y tarros destapados con agua de lluvia en el patio trasero de una vivienda.",
        "Tanque plástico sin tapa con agua quieta junto a la entrada de una casa.",
        "Materas y platos de plantas con agua estancada en un antejardín.",
        "Botellas y recipientes abandonados con agua acumulada en un lote vacío.",
    ),
    "llantas": (
        "Pila de llantas viejas a la intemperie, varias con agua acumulada adentro.",
        "Llantas apiladas detrás de un taller, retienen agua desde las últimas lluvias.",
        "Dos llantas tiradas en la orilla de la vía con agua en su interior.",
        "Llantas usadas como cerco en una huerta, con agua estancada.",
    ),
    "residuos": (
        "Basura acumulada en una esquina con envases que retienen agua de lluvia.",
        "Escombros y bolsas plásticas en un lote, se forman pozos de agua entre los residuos.",
        "Acumulación de tapas, vasos desechables y latas en zona verde con agua.",
        "Electrodomésticos viejos abandonados en la calle que acumulan agua.",
    ),
    "canal_o_charco": (
        "Charco grande que no se seca hace varios días junto a un canal de drenaje.",
        "Canal de aguas lluvias obstruido con hojas, el agua quedó estancada.",
        "Sumidero tapado en la calle, se forma un charco permanente.",
        "Zanja con agua quieta y maleza alta a un costado del andén.",
    ),
    "otro": (
        "Piscina inflable abandonada con agua turbia en un patio.",
        "Canoa de techo rota que deja agua empozada en el alero.",
        "Bebedero de animales sin lavar con agua verdosa.",
        "Objeto metálico en un solar que acumula agua, conviene revisarlo.",
    ),
}
FACTORS = {
    "recipiente_con_agua": ["recipientes destapados", "agua quieta"],
    "llantas": ["llantas a la intemperie", "agua acumulada"],
    "residuos": ["residuos con envases", "agua de lluvia retenida"],
    "canal_o_charco": ["agua estancada", "drenaje obstruido"],
    "otro": ["objeto que acumula agua"],
}
# Prioridad sugerida coherente con cada texto (misma posición que en TEXTS).
TEXT_PRIORITY = {
    "recipiente_con_agua": ("alta", "alta", "media", "media"),
    "llantas": ("alta", "alta", "media", "media"),
    "residuos": ("media", "alta", "baja", "media"),
    "canal_o_charco": ("alta", "media", "media", "baja"),
    "otro": ("media", "media", "media", "baja"),
}
JUSTIFICATION = {
    "alta": "Se describe agua estancada en cantidad o en varios recipientes; conviene revisarlo pronto.",
    "media": "Hay agua acumulada en un recipiente u objeto puntual que puede vaciarse.",
    "baja": "La descripción es general o no confirma agua acumulada visible.",
}


def sector_wkt(center_lat: float, center_lon: float, dlat: float, dlon: float) -> str:
    """Cuadrado de ±0.008° de longitud y ±0.006° de latitud, como en el servidor simulado."""
    w, e = center_lon + dlon - 0.008, center_lon + dlon + 0.008
    s, n = center_lat + dlat - 0.006, center_lat + dlat + 0.006
    return f"POLYGON(({w} {s}, {e} {s}, {e} {n}, {w} {n}, {w} {s}))"


def build_reports(center_lat: float, center_lon: float, now: datetime) -> list[dict]:
    """Genera los 24 reportes de forma determinista (solo reported_at depende de `now`)."""
    rng = random.Random(42)
    used: dict[str, int] = {}  # rota los textos de cada categoría para que no se repitan
    out = []
    for i in range(N_REPORTS):
        category = rng.choice(CATEGORIES)
        rng.choice(PRIORITIES)  # se conserva la llamada para no alterar la secuencia reproducible
        idx = used.get(category, 0) % len(TEXTS[category])
        used[category] = idx + 1
        priority = TEXT_PRIORITY[category][idx]
        cluster = i % 3  # tres focos de concentración ficticios
        status = rng.choice(STATUS_POOL)
        days = rng.randrange(14)
        hours = rng.randrange(24)
        lat = center_lat + (cluster - 1) * 0.01 + (rng.random() - 0.5) * 0.012
        lon = center_lon + (cluster - 1) * 0.008 + (rng.random() - 0.5) * 0.012
        out.append({
            "description": TEXTS[category][idx],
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
            factors=FACTORS[item["category"]], suggested_priority=item["suggested_priority"],
            justification=JUSTIFICATION[item["suggested_priority"]],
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
