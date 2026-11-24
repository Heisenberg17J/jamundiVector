-- Consulta espacial (b): reportes a <= 300 m de un punto, ordenados por distancia.
-- ST_DWithin sobre geography usa METROS reales (esferoide WGS 84) y aprovecha el índice GiST.
-- Punto de referencia: el reporte sintético más reciente (se puede reemplazar por un punto fijo,
-- p. ej. ST_SetSRID(ST_MakePoint(-76.548, 3.25), 4326)::geography).
-- Uso: docker compose exec -T db psql -U jamundi -d jamundi -f - < database/spatial_queries/02_reportes_cercanos_300m.sql

WITH origen AS (
    SELECT id, geom
    FROM reports
    WHERE source_type = 'synthetic'
    ORDER BY reported_at DESC, id
    LIMIT 1
)
SELECT r.id, r.category, r.status, r.priority_level,
       round(ST_Distance(r.geom::geography, o.geom::geography)::numeric, 1) AS distancia_m
FROM origen o
JOIN reports r
  ON r.id <> o.id
 AND ST_DWithin(r.geom::geography, o.geom::geography, 300)
ORDER BY ST_Distance(r.geom::geography, o.geom::geography)
LIMIT 20;
