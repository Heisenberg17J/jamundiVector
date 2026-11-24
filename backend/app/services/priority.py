"""Regla de prioridad transparente (docs/architecture.md §4). Es de demostración, no un modelo validado."""

BASE_BY_PRIORITY = {"baja": 25, "media": 55, "alta": 85}
BASE_SIN_CLASIFICACION = 50
BONUS_POR_VECINO = 5
BONUS_MAXIMO = 15
UMBRAL_ALTA = 70
UMBRAL_MEDIA = 40


def compute_priority(suggested_priority: str | None, neighbors: int) -> tuple[int, str]:
    """Devuelve (score 0..100, nivel).

    base  = {baja: 25, media: 55, alta: 85}[suggested_priority] si hay clasificación válida, 50 si no.
    bonus = min(15, 5 * vecinos)  (vecinos = reportes a <= 300 m, sin contar el propio ni descartados).
    score = clamp(base + bonus, 0, 100); nivel = alta (>=70) | media (>=40) | baja.
    """
    base = BASE_BY_PRIORITY.get(suggested_priority, BASE_SIN_CLASIFICACION) if suggested_priority else BASE_SIN_CLASIFICACION
    bonus = min(BONUS_MAXIMO, BONUS_POR_VECINO * max(0, neighbors))
    score = max(0, min(100, base + bonus))
    if score >= UMBRAL_ALTA:
        level = "alta"
    elif score >= UMBRAL_MEDIA:
        level = "media"
    else:
        level = "baja"
    return score, level


def count_neighbors(db, report_id, radius_m: int = 300) -> int:
    """Reportes a <= radius_m (geography), sin contar el propio ni los 'descartado'."""
    from sqlalchemy import text

    return int(
        db.execute(
            text(
                "SELECT count(*) FROM reports r, reports me "
                "WHERE me.id = :rid AND r.id <> me.id AND r.status <> 'descartado' "
                "AND ST_DWithin(r.geom::geography, me.geom::geography, :radius)"
            ),
            {"rid": report_id, "radius": radius_m},
        ).scalar()
        or 0
    )
