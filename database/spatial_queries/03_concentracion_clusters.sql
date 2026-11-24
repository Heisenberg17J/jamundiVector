-- Consulta espacial (c): concentración de reportes (posibles focos) con ST_ClusterDBSCAN.
-- eps = 0.0027 grados (~300 m en el ecuador; en coordenadas geográficas es aproximado), minpoints = 2.
-- Los reportes descartados no cuentan. cluster_id NULL = reporte aislado (ruido).
-- Uso: docker compose exec -T db psql -U jamundi -d jamundi -f - < database/spatial_queries/03_concentracion_clusters.sql

WITH agrupados AS (
    SELECT id, geom, priority_score,
           ST_ClusterDBSCAN(geom, eps := 0.0027, minpoints := 2) OVER () AS cluster_id
    FROM reports
    WHERE status <> 'descartado'
)
SELECT cluster_id,
       count(*)                                         AS reportes,
       round(avg(priority_score)::numeric, 1)           AS prioridad_media,
       round(ST_Y(ST_Centroid(ST_Collect(geom)))::numeric, 5) AS centro_lat,
       round(ST_X(ST_Centroid(ST_Collect(geom)))::numeric, 5) AS centro_lon
FROM agrupados
WHERE cluster_id IS NOT NULL
GROUP BY cluster_id
ORDER BY reportes DESC;

-- Alternativa: rejilla de ~500 m con ST_SnapToGrid (celdas con 2 o más reportes).
SELECT ST_AsText(ST_SnapToGrid(geom, 0.0045)) AS celda, count(*) AS reportes
FROM reports
WHERE status <> 'descartado'
GROUP BY 1
HAVING count(*) >= 2
ORDER BY reportes DESC;
