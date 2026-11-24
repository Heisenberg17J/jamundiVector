-- Consulta espacial (a): reportes dentro de cada sector demo.
-- Operador: ST_Within(punto, poligono) -> verdadero si el punto está dentro del polígono.
-- Uso: docker compose exec -T db psql -U jamundi -d jamundi -f - < database/spatial_queries/01_reportes_por_sector.sql

-- Conteo por sector (incluye sectores sin reportes) y por nivel de prioridad.
SELECT n.name                                        AS sector,
       count(r.id)                                   AS reportes,
       count(r.id) FILTER (WHERE r.priority_level = 'alta')  AS alta,
       count(r.id) FILTER (WHERE r.priority_level = 'media') AS media,
       count(r.id) FILTER (WHERE r.priority_level = 'baja')  AS baja
FROM neighborhoods n
LEFT JOIN reports r ON ST_Within(r.geom, n.geom)
GROUP BY n.id, n.name
ORDER BY n.name;

-- Detalle: cada reporte con el sector que lo contiene (calculado con ST_Within, no con la FK).
SELECT n.name AS sector, r.id, r.category, r.status, r.priority_level,
       round(ST_Y(r.geom)::numeric, 5) AS latitud,
       round(ST_X(r.geom)::numeric, 5) AS longitud
FROM neighborhoods n
JOIN reports r ON ST_Within(r.geom, n.geom)
ORDER BY n.name, r.priority_score DESC
LIMIT 20;

-- Reportes que no caen en ningún sector demo.
SELECT count(*) AS reportes_fuera_de_sectores
FROM reports r
WHERE NOT EXISTS (SELECT 1 FROM neighborhoods n WHERE ST_Within(r.geom, n.geom));
