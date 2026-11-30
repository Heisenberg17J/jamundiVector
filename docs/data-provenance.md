# Procedencia de los datos — JamundiEco-Vector

Estado: 23-nov-2026. Este prototipo **no incorpora ningún dato real** de vigilancia, cartografía ni población.

## 1. Qué hay en la base de datos

| Dato | Origen | Cómo se identifica |
|---|---|---|
| 24 reportes de demostración | **Sintéticos**, generados por `backend/scripts/seed.py` con semilla 42 (`random.Random(42)`); solo `reported_at` depende de la fecha de ejecución | `reports.source_type = 'synthetic'`; la API devuelve `"source_type": "synthetic"`; las descripciones son textos variados de ejemplo, sin datos personales ni direcciones; la interfaz los marca con la etiqueta «Demo»; la clasificación asociada tiene `model_name = 'seed-sintetico'` |
| Reportes creados desde la API o el frontend | Texto escrito por quien usa el prototipo (pruebas manuales, demostración) | `source_type = 'citizen_report'` |
| 2 zonas ("Zona A" y "Zona B") | **Ficticios**: rectángulos de ±0.008° de longitud y ±0.006° de latitud alrededor del centro de demostración | `neighborhoods.is_demo = true`, `source_name = 'Geometría de demostración (ficticia)'`; la API los expone en `properties.is_demo` y `properties.source_name` |
| Centro del mapa `3.26, -76.54` | **Ficticio y por verificar** en un mapa; se eligió solo para ubicar los puntos cerca de Jamundí | Configurable con `DEMO_CENTER_LAT` / `DEMO_CENTER_LON` |
| Clasificaciones de Ollama | Salida de `llama3.2` (3B) sobre el texto del reporte; es una **sugerencia no verificada** | `classifications.model_name` distinto de `seed-sintetico`; `is_valid` indica si pasó validación |

Los reportes sintéticos no contienen nombres, teléfonos ni direcciones. Las coordenadas se generan alrededor de tres
focos ficticios (desplazamientos de 0.01° de latitud y 0.008° de longitud entre focos, más ruido de ±0.002°).

## 2. Lo que NO hay

- No hay estadísticas epidemiológicas incorporadas (casos de dengue, índices aédicos, SIVIGILA, etc.).
- No hay límites de barrios, comunas ni veredas reales de Jamundí.
- No hay datos de clima, población ni cobertura de servicios.
- Cualquier cifra del tablero (totales, prioridades, conteos por sector) describe únicamente los datos sintéticos y las
  pruebas manuales; no describe la realidad de Jamundí.

## 3. Cómo distinguir sintético de real en la práctica

API:

```powershell
# Conteo sintéticos vs ciudadanos (el dashboard ya lo trae)
curl.exe -s "http://localhost:8000/api/v1/dashboard/summary"
curl.exe -s "http://localhost:8000/api/v1/reports?source_type=synthetic&limit=1"
```

Base de datos:

```powershell
docker compose exec db psql -U jamundi -d jamundi -c "SELECT source_type, count(*) FROM reports GROUP BY 1;"
docker compose exec db psql -U jamundi -d jamundi -c "SELECT name, is_demo, source_name FROM neighborhoods;"
```

`python -m scripts.seed --reset` borra **solo** los reportes `synthetic` y los sectores `is_demo = true`; los
`citizen_report` se conservan. `DELETE /reports/{id}` solo permite borrar sintéticos (409 para el resto).

## 4. Antes de usar cartografía o datos reales

Ninguna capa real debe entrar al sistema sin dejar constancia de lo siguiente:

1. **Fuente** institucional exacta (entidad, nombre de la capa, URL o documento) → `neighborhoods.source_name`.
2. **Fecha** de publicación o corte → `neighborhoods.source_date`.
3. **Licencia / condiciones de uso** que permitan reutilizarla y redistribuirla; si hay restricciones, no se versiona en el repositorio.
4. **Sistema de referencia (SRID)** original. Todo se almacena en WGS 84 (SRID 4326); si la fuente usa otro (p. ej. MAGNA-SIRGAS / Colombia Bogotá, EPSG:3116 o EPSG:9377) hay que transformar con `ST_Transform` y documentar la conversión.
5. **Validación geométrica** (`ST_IsValid`), tipo `Polygon` (el esquema no admite `MultiPolygon` sin migración) y revisión visual contra un mapa base.
6. Marcar `is_demo = false` solo cuando 1–4 estén documentados, y corregir el centro del mapa (`DEMO_CENTER_*`).
7. Si se incorporan datos epidemiológicos o de personas: revisar habeas data (Ley 1581 de 2012), anonimizar y obtener autorización de la entidad que los custodia. Este prototipo no está preparado para ello.
