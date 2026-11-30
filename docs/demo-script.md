# Guion de demostración (3–5 minutos)

Orden: dashboard → crear reporte → FastAPI y PostgreSQL → geometría PostGIS → clasificación → mapa → cambio de estado → notificación → cierre.
Comandos en PowerShell desde la raíz del repositorio. Nota: PowerShell rompe las tildes al enviar JSON; en los comandos use texto sin tildes
o cree el reporte desde Swagger (`/docs`) o desde el formulario del frontend.

## Preparación (antes de presentar, ~2 min)

```powershell
docker compose up -d
cd backend
uv run python -m scripts.seed --reset          # deja 24 sintéticos + 2 sectores demo (conserva los reportes ciudadanos previos)
uv run uvicorn app.main:app --port 8000        # terminal 1
ollama run llama3.2 "hola"                     # terminal 2: precarga el modelo en memoria (evita la primera latencia en frío)
# Comprobación rápida
curl.exe -s http://localhost:8000/api/v1/health
```

Esperado: `{"api":"ok","database":"ok","ollama":"ok","notifications":"simulado"}`. Tenga a mano: frontend en `http://localhost:3000`
y Swagger en `http://localhost:8000/docs`. Defina estas variables una vez:

```powershell
$API = 'http://localhost:8000/api/v1'
```

## 1. Dashboard con aviso de datos sintéticos (30 s)

Frontend: abrir `/panel` y señalar la etiqueta «Demo» de los registros de demostración y la línea «Incluye N registros de demostración». Sin frontend:

```powershell
curl.exe -s "$API/dashboard/summary"
```

Decir: "Estos 24 reportes son sintéticos (semilla 42); el centro y los sectores son ficticios. No es vigilancia epidemiológica."
Señalar `synthetic_count` frente a `citizen_count` (los ciudadanos de pruebas previas también cuentan).

## 2. Crear un reporte (40 s)

Frontend: formulario, clic en el mapa para elegir ubicación, enviar. O por API:

```powershell
$body = @{ description = 'Cinco llantas viejas llenas de agua de lluvia detras de la cancha'; category = 'llantas'; latitude = 3.2595; longitude = -76.5398 } | ConvertTo-Json
$r = Invoke-RestMethod -Method Post -Uri "$API/reports" -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
$r | Format-List id, status, classification_status, priority_level, priority_score
```

Esperado (201): `status=nuevo`, `classification_status=pendiente`, prioridad media 50. Decir: "La API responde de inmediato; la clasificación corre en segundo plano."

## 3. Respuesta de FastAPI y registro en PostgreSQL (40 s)

```powershell
docker compose exec db psql -U jamundi -d jamundi -c "SELECT id, status, classification_status, priority_level, source_type, created_at FROM reports ORDER BY created_at DESC LIMIT 1;"
```

Mostrar que el mismo `id` devuelto por la API está en la tabla `reports` (`source_type = citizen_report`).

## 4. Geometría y consulta PostGIS (60 s)

```powershell
docker compose exec db psql -U jamundi -d jamundi -c "SELECT id, ST_AsText(geom) AS geom, ST_SRID(geom) AS srid, ST_Y(geom) AS lat, ST_X(geom) AS lon FROM reports ORDER BY created_at DESC LIMIT 1;"
# a) reportes por sector (ST_Within)
Get-Content database\spatial_queries\01_reportes_por_sector.sql -Raw -Encoding utf8 | docker compose exec -T db psql -U jamundi -d jamundi
# b) reportes a <= 300 m de un punto (ST_DWithin sobre geography, en metros)
docker compose exec db psql -U jamundi -d jamundi -c "SELECT r.id, r.priority_level, round(ST_Distance(r.geom::geography, p.g)::numeric,1) AS distancia_m FROM reports r, (SELECT ST_SetSRID(ST_MakePoint(-76.5398,3.2595),4326)::geography AS g) p WHERE ST_DWithin(r.geom::geography, p.g, 300) ORDER BY distancia_m LIMIT 5;"
# c) concentraciones (ST_ClusterDBSCAN)
Get-Content database\spatial_queries\03_concentracion_clusters.sql -Raw -Encoding utf8 | docker compose exec -T db psql -U jamundi -d jamundi
```

Decir: la geometría es `Point` SRID 4326 con índice GiST; `ST_DWithin` sobre `geography` mide en metros reales; el número de vecinos a 300 m
alimenta la prioridad. Evite `02_reportes_cercanos_300m.sql` tal cual: toma como origen el reporte más reciente de cualquier tipo y, con
reportes ciudadanos recientes lejos de los demás devolvía 0 filas; ya filtra por reportes sintéticos (D-01 resuelto). La consulta (b) de arriba usa un punto fijo.

## 5. Clasificación con Ollama o revisión manual (40 s)

Esperar ~10–15 s (CPU) y consultar:

```powershell
$d = Invoke-RestMethod "$API/reports/$($r.id)"
$d | Select-Object classification_status, priority_level, priority_score
$d.classification | Format-List
```

Esperado: `classification_status=clasificado`, categoría `llantas`, prioridad sugerida `alta`, justificación breve. En la UI el detalle se actualiza solo (consulta cada 3 s mientras esté pendiente).
Decir: "Es una **sugerencia** de un modelo local de 3B, validada por el servidor contra listas cerradas; no es un diagnóstico."

**Plan B si Ollama tarda más de ~20 s o no responde:**

- Mostrar un reporte ya clasificado: `curl.exe -s "$API/reports?limit=1&source_type=synthetic"` (los sintéticos traen clasificación de la semilla).
- Mostrar el camino de fallo a propósito: detener la API y arrancarla con
  `$env:OLLAMA_ENABLED='false'; uv run uvicorn app.main:app --port 8000`. Un reporte nuevo queda `fallida` ("Clasificación automática deshabilitada"),
  se conserva con prioridad base 50 y puede revisarse manualmente (o reintentarse con `POST $API/reports/{id}/classify`). Decir: "Si el modelo falla, no se pierde el reporte."
- Evidencia ya medida: tres casos en vivo (representativo, ambiguo, malicioso) en [ollama-prompt.md](ollama-prompt.md).

## 6. Mapa (30 s)

Frontend: mapa con marcadores por prioridad, zonas de referencia y el reporte nuevo. Sin frontend:

```powershell
curl.exe -s "$API/reports/geojson?source_type=citizen_report"
curl.exe -s "$API/neighborhoods"
```

Decir: GeoJSON con `[longitud, latitud]`; los sectores son rectángulos ficticios (`is_demo=true`).

## 7. Cambio de estado y dashboard (40 s)

```powershell
foreach ($s in 'en_revision','asignado','atendido') {
  Invoke-RestMethod -Method Patch -Uri "$API/reports/$($r.id)/status" -ContentType 'application/json' -Body (@{ to_status = $s; note = 'demo'; operator_name = 'operador' } | ConvertTo-Json) | Out-Null
}
(Invoke-RestMethod "$API/reports/$($r.id)").history | Format-Table from_status, to_status, operator_name
curl.exe -s "$API/dashboard/summary"
# transición inválida -> 409
curl.exe -s -X PATCH "$API/reports/$($r.id)/status" -H "Content-Type: application/json" -d '{\"to_status\":\"nuevo\"}'
```

Esperado: historial `nuevo→en_revision→asignado→atendido`, `attended` +1 en el tablero y `409` con "Transición no permitida: atendido -> nuevo".

## 8. Notificación (FCM real o simulada) (30 s)

```powershell
curl.exe -s -X POST "$API/notifications/test"
docker compose exec db psql -U jamundi -d jamundi -c "SELECT kind, mode, result, created_at FROM notification_logs ORDER BY created_at DESC LIMIT 3;"
```

- **Modo simulado** (por defecto): `{"mode":"simulado","result":"simulada",...}`. Decir con claridad: "Aquí **no se envió nada** a ningún dispositivo; solo se registra el intento." La prioridad alta registra además una fila `high_priority`.
- **Modo real** (solo si Angelo configuró Firebase, ver [firebase-setup.md](firebase-setup.md)): `{"mode":"real","result":"enviada"}` y el navegador suscrito recibe el aviso. Esto **aún no se ha probado** (ver [known-limitations.md](known-limitations.md)).

## 9. Cierre (30 s)

- **Valor social**: canal simple para que la comunidad señale posibles criaderos y para que quien revisa ordene su trabajo por prioridad y cercanía, con trazabilidad (historial de estados).
- **Límites** (decirlos en voz alta): datos y sectores sintéticos; no diagnostica ni predice ni reemplaza SIVIGILA; la prioridad es una regla de demostración no validada; el modelo de 3B puede equivocarse (por eso es solo sugerencia); sin autenticación; FCM real sin probar.
- **Siguiente paso**: cartografía oficial con fuente/licencia documentada, validar la regla con expertos de salud pública, autenticación de operadores y notificaciones reales.
