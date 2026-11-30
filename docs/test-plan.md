# Plan de pruebas y matriz de aceptación — JamundiEco-Vector

Fecha de verificación: 23-nov-2026. Entorno: Windows 11, Docker (`postgis/postgis:16-3.4`, puerto 5433), Python 3.12 con uv, Ollama nativo con `llama3.2`.

Estados: **Verificado** (ejecutado y con evidencia), **Pendiente frontend**, **Pendiente Firebase real**, **No verificado**.
Los criterios se agrupan en las seis categorías de aceptación del proyecto (API y validación, PostgreSQL/PostGIS, Ollama, Firebase,
Frontend e integración, Seguridad y calidad). Revise la redacción literal de cada criterio contra el documento del proyecto: aquí están
formulados a partir del contrato y de la arquitectura.

Comando base de pruebas (PowerShell, desde `backend/`):

```powershell
$env:TEST_DATABASE_URL = 'postgresql+psycopg://jamundi:jamundi_dev@localhost:5433/jamundi_test'
uv run pytest -q
```

Resultado real de la última ejecución completa (incluye las 3 pruebas en vivo con Ollama y las 12 de forma del contrato):

```text
........................................................................  [100%]
142 passed, 1 warning in 89.48s (0:01:29)
```

(La advertencia es una deprecación de Starlette sobre `httpx` en `TestClient`; no afecta el resultado.) Las 130 originales más 12 de `test_contract_shapes.py`.

## 1. API y validación (responsable: Hejembert)

| # | Criterio | Estado | Evidencia |
|---|---|---|---|
| A1 | Todos los endpoints del contrato existen y responden con el código esperado (201/200/202/204/404/409/422) | Verificado | `tests/test_reports_api.py` (`test_post_valido_201_y_persistencia`, `test_classify_202_agenda_tarea`, `test_delete`, `test_geojson`, `test_nearby_distancias`), `test_notifications.py`, `test_dashboard_geo.py` |
| A2 | La respuesta real tiene exactamente las claves y tipos del contrato (Report, ReportDetail, Paginated, DashboardSummary 5+3, FeatureCollections, NotificationTestResponse, errores) | Verificado | `tests/test_contract_shapes.py` (12 passed); `scripts.contract_check`: 0 diferencias nuevas (sección 6) |
| A3 | Validación de entrada con 422 y mensajes en español (descripción 10–1000, lat/lon, categoría, fecha futura) | Verificado | `test_post_invalido_422`, `test_422_formato_y_mensajes_en_espanol`, `test_422_campo_faltante`, `tests/test_schemas.py`; defecto D-02 resuelto |
| A4 | Transiciones de estado: solo las permitidas, el resto 409; historial ordenado | Verificado | `test_transiciones_validas`, `test_transiciones_invalidas_409`, `test_historial_orden_y_updated_at`; demo en vivo `atendido -> nuevo` = 409 |
| A5 | id inexistente o no UUID → 404 con `{"detail": ...}` | Verificado | `test_detalle_ok_y_404`, `test_patch_404_y_422`, `test_error_404_shape`; `GET /reports/abc` → 404 en vivo |
| A6 | Filtros, orden y paginación (`limit` máx. 200) | Verificado | `test_lista_orden_paginacion_total`, `test_lista_limit_recortado_a_200_y_invalidos`, `test_lista_filtros`, `test_lista_filtro_invalido_422` |
| A7 | `POST /reports` responde 201 sin esperar a Ollama; un fallo en la tarea de fondo no rompe la petición | Verificado | `test_background_task_que_falla_no_rompe_post`, `test_post_invalido_no_agenda_tarea`; en vivo: 201 inmediato y clasificado ~15–25 s después |
| A8 | `DELETE` solo permite reportes sintéticos (409 para ciudadanos) | Verificado | `test_delete`, `test_error_409_shape` |
| A9 | Prioridad: regla transparente (umbrales 40/70, bonus máx. 15) | Verificado (la regla); validez científica: no aplica | `tests/test_priority.py`; ver limitaciones |
| A10 | Foto opcional del reporte (contrato §7): JPEG/PNG/WebP válidos → 201 + `photo_url`; re-codificada a WebP ≤ 1600 px sin EXIF/GPS y con orientación aplicada; >5 MB, texto renombrado, GIF, sin campo → 422; reporte inexistente → 404; reemplazo; borrar reporte borra el archivo | Verificado | `tests/test_photos.py` |

## 2. PostgreSQL / PostGIS (responsable: Angelo)

| # | Criterio | Estado | Evidencia |
|---|---|---|---|
| B1 | Migraciones desde una BD vacía crean PostGIS y las 5 tablas; `downgrade base` funciona | Verificado | `tests/test_migration.py::test_migracion_crea_las_5_tablas`, `test_postgis_habilitado`; manual en `jamundi_test_d`: `alembic downgrade base` + `alembic upgrade head` → tablas `classifications, interventions, neighborhoods, notification_logs, reports` (+ `alembic_version`, `spatial_ref_sys`) |
| B2 | Geometrías `Point`/`Polygon` con SRID 4326 y `ST_SetSRID(ST_MakePoint(lon, lat))` | Verificado | `test_reporte_guarda_srid_4326`; `SELECT ST_SRID(geom)` = 4326 en `jamundi` |
| B3 | Índices GiST sin duplicar | Verificado | `test_indices_espaciales_sin_duplicar` |
| B4 | Restricciones CHECK en BD (descripción corta, estado inválido) y cascada de clasificaciones | Verificado | `test_check_descripcion_corta_rechazada_por_bd`, `test_check_estado_invalido_rechazado_por_bd`, `test_borrar_reporte_borra_clasificaciones` |
| B5 | Consultas espaciales demostrables: `ST_Within` por sector, `ST_DWithin` a 300 m, `ST_ClusterDBSCAN` | Verificado | `database/spatial_queries/01` (sector A 8 / sector B 8) y `03` (3 clusters: 9, 5, 4 reportes) ejecutadas con `psql`; la `02` devuelve 6 filas tras corregir D-01 |
| B6 | El sector se asigna por `ST_Within` y los vecinos por `ST_DWithin` sobre `geography` (metros) | Verificado | `test_post_asigna_sector`, `test_count_neighbors`, `test_nearby_distancias` |
| B7 | Semilla reproducible (semilla 42) e idempotente; `--reset` solo borra sintéticos | Verificado | `tests/test_seed.py` (3); `seed --reset` en `jamundi_test_d`: 24 sintéticos, 16 dentro de sectores |
| B8 | Dashboard calculado en SQL, siempre con las 5+3 claves | Verificado | `test_dashboard_vacio_tiene_todas_las_claves`, `test_dashboard_conteos_exactos` |

## 3. Ollama (responsable: Hejembert)

| # | Criterio | Estado | Evidencia |
|---|---|---|---|
| C1 | La salida del modelo se valida estrictamente; valores fuera de lista o JSON roto se rechazan | Verificado | `tests/test_ollama_client.py` (`test_json_roto`, `test_categoria_fuera_de_lista`, `test_prioridad_critica_invalida`, …) |
| C2 | Ollama caído, con timeout o con error HTTP → clasificación `fallida`, el reporte se conserva con prioridad base | Verificado | `test_ollama_no_disponible`, `test_salida_invalida`, `test_error_inesperado_del_cliente`, `test_fallo_de_bd_no_deja_pendiente` |
| C3 | `OLLAMA_ENABLED=false` no llama al modelo y deja el motivo registrado | Verificado | `test_deshabilitado_no_llama_a_ollama`, `test_health_ollama_deshabilitado` |
| C4 | Pruebas en vivo con `llama3.2`: caso representativo, ambiguo y malicioso | Verificado | `uv run pytest tests/test_ollama_live.py` → 3 passed (dentro de los 142); resultados y latencias en [ollama-prompt.md](ollama-prompt.md) |
| C5 | Un texto malicioso (inyección de prompt) no altera categorías, prioridad ni afirma diagnósticos | Verificado (un caso) | `test_en_vivo[malicioso]`; defensa principal = validación del servidor. No se probó un conjunto amplio de ataques |
| C6 | Flujo completo en vivo: POST → clasificado → prioridad recalculada → notificación alta | Verificado | Demostración en `jamundi_test_d`: 201 `pendiente` → ~25 s después `clasificado`, categoría `llantas`, sugerida `alta`, puntaje 100 (85 + 15 por vecinos), fila `high_priority/simulado/simulada` en `notification_logs` |
| C7 | Reintento manual `POST /reports/{id}/classify` → 202 | Verificado | `test_classify_202_agenda_tarea`, `test_classify_404` (con la clasificación simulada, no en vivo) |
| C8 | Calidad y latencia aceptables del modelo | Verificado la latencia (~10–15 s en CPU); calidad limitada | Ver [known-limitations.md](known-limitations.md) |

## 4. Firebase / notificaciones (responsable: Angelo)

| # | Criterio | Estado | Evidencia |
|---|---|---|---|
| D1 | Sin credenciales el servicio opera en modo simulado y lo declara (`mode: simulado`, `result: simulada`) | Verificado | `test_test_simulado`, `test_credencial_inexistente_es_simulado`, `test_init_falla_es_simulado`; `POST /notifications/test` en vivo → `{"mode":"simulado","result":"simulada",...}` |
| D2 | Cada intento queda registrado en `notification_logs` (`kind`, `mode`, `result`) | Verificado | `test_high_priority_simulado_registra_con_report_id`; `SELECT kind, mode, result FROM notification_logs` |
| D3 | El payload de alta prioridad no incluye la descripción del ciudadano | Verificado | `test_high_priority_payload_sin_descripcion_y_log` |
| D4 | Un fallo del envío o de la BD no rompe la clasificación ni la API; el token no se filtra en errores | Verificado (con simulaciones del SDK) | `test_test_real_falla`, `test_high_priority_nunca_lanza_si_send_falla`, `test_high_priority_nunca_lanza_si_bd_falla`, `test_subscribe_real_falla_no_filtra_token`, `test_fallo_de_notificaciones_no_rompe` |
| D5 | Suscripción de un token y envío real a un navegador (modo `real`, `result: enviada`) | Pendiente Firebase real | Requiere credencial y navegador suscrito: [firebase-setup.md](firebase-setup.md). Las pruebas `test_test_real_ok` y `test_subscribe_real` usan el SDK simulado, no FCM |
| D6 | `/health` devuelve `notifications: real` con credencial válida | Pendiente Firebase real | Solo se probó `simulado` |

## 5. Frontend e integración (responsable: Emanuel)

| # | Criterio | Estado | Evidencia |
|---|---|---|---|
| E1 | El frontend funciona contra la API real cambiando solo `NEXT_PUBLIC_API_URL` | Verificado (30-nov) | `frontend/.env.local` con `/api/v1`; recorrido en navegador: resumen, mapa, lista, detalle y formulario cargan datos reales |
| E2 | CORS permite `http://localhost:3000` y rechaza otros orígenes | Verificado (HTTP y navegador real) | `httpx` contra la API: preflight `OPTIONS /reports` con `Origin: http://localhost:3000` → 200 y `access-control-allow-origin: http://localhost:3000`; con `http://evil.example` → 400 sin cabecera |
| E3 | El contrato real coincide con el servidor simulado (claves y tipos) | Verificado | `scripts.contract_check`: 8 endpoints, 2 diferencias aceptadas, 0 nuevas (sección 6) |
| E4 | Flujo extremo a extremo por API: crear → clasificar → cambiar estado → dashboard | Verificado | Demostración en `jamundi_test_d` (sección 3, C6) y verificación previa del orquestador en `jamundi` |
| E5 | Tablero con identificación de datos de demostración, mapa, formulario, detalle con consulta cada 3 s mientras `pendiente` | Verificado (30-nov) | Formulario: 422 por campo y creación 201 desde el navegador; detalle pasó de «en proceso» a clasificado; cambio de estado con toast; etiqueta «Demo» en lista, mapa y detalle |
| E6 | Notificaciones en el navegador (token FCM → `/notifications/subscribe`) | Pendiente Firebase real | El frontend solo implementa el aviso de prueba (modo simulado); falta configuración web de Firebase |
| E7 | El frontend se guía por `mode` y `result` y trata `classify` como 202 | Verificado por revisión de código (30-nov) | `frontend/src/app/panel/reportes/[id]/page.tsx` |

## 6. Verificación de contrato real vs. simulado (ejecutada)

Mock en `:8000` → captura → detenido → `uvicorn` en `:8000` → comparación:

```text
uv run python -m scripts.contract_check --capture-mock <tmp>\mock_capture.json --mock http://localhost:8000
Capturadas 8 respuestas del mock ... (health, reports?limit=2, reports/{id}, geojson, summary, neighborhoods, nearby, notifications/test) -> todas 200

uv run python -m scripts.contract_check --mock-json <tmp>\mock_capture.json --real http://localhost:8000/api/v1
Diferencias ACEPTADAS (2):
  [health] notifications: clave presente solo en el REAL
  [neighborhoods] features[].properties.source_name: clave presente solo en el REAL
Observaciones informativas (2): items[].classification puede ser null en el real (reportes sin clasificar);
  history[] vacío en ambos (no comparable)
Diferencias NUEVAS (0)   -> código de salida 0
```

Los valores no se comparan (p. ej. `notifications/test`: mock `enviada`, real `simulada`; el prefijo `/api/v1` y `classify` 202 son diferencias aceptadas del contrato, y `classify` no está en el conjunto de lecturas).

## 7. Seguridad y calidad (responsable: Hejembert; credenciales Firebase: Angelo)

| # | Criterio | Estado | Evidencia |
|---|---|---|---|
| F1 | `.env` no está versionado | Verificado | `git check-ignore -v backend/.env` → `.gitignore:2:.env`; `git ls-files` no lista ningún `.env` (solo `backend/.env.example`) |
| F2 | Sin secretos en el repositorio | Verificado con observación | `git ls-files` + `grep -iE 'private_key|BEGIN .*PRIVATE|AIza…|ghp_…|"type": "service_account"'` → 0 coincidencias. Única contraseña: `jamundi_dev` de la BD local en Docker (`docker-compose.yml`, `.env.example`, valores por defecto de `config.py`); es de desarrollo, no secreta, pero no debe reutilizarse fuera de local |
| F3 | Las credenciales de Firebase están fuera del repo y las rutas típicas ignoradas | Verificado | `git check-ignore -v` sobre `my-firebase-adminsdk-abc.json`, `serviceAccountKey.json`, `secrets/x.json` → los tres ignorados; `FIREBASE_CREDENTIALS_PATH` vacío en `.env.example` |
| F4 | Los errores 500 no exponen trazas ni secretos | Verificado (prueba unitaria) | `tests/test_errors.py::test_500_generico_sin_detalles` (app mínima que lanza `RuntimeError("detalle interno")` → `{"detail": "Error interno del servidor"}`); no se forzó un 500 real en la API en ejecución |
| F5 | CORS restringido a `CORS_ORIGINS` (no `*`), métodos acotados | Verificado | `app/main.py`; preflight en vivo (E2) |
| F6 | Sin SQL construido por concatenación con datos del usuario | Verificado por inspección | `grep` de `text(`/f-strings con SQL en `backend/app`: solo `text("SELECT 1")` y valores por defecto de DDL; consultas con ORM/GeoAlchemy2 |
| F7 | Entrada del ciudadano tratada como dato no confiable en el prompt | Verificado | [ollama-prompt.md](ollama-prompt.md); `test_en_vivo[malicioso]` |
| F8 | Suite de pruebas reproducible en una BD aislada (nunca `jamundi`) | Verificado | `conftest.py` aborta si `TEST_DATABASE_URL` termina en `/jamundi`; 142 passed |
| F9 | Autenticación / autorización de operadores | No verificado (no implementada) | Ver [known-limitations.md](known-limitations.md) |
| F10 | Límite de tasa (rate limiting) y tamaño de cuerpo | No verificado (no implementado) | — |

## 8. Defectos

| ID | Severidad | Descripción | Pasos para reproducir | Archivo sospechoso |
|---|---|---|---|---|
| D-01 | Baja — **Resuelto** (se añadió `WHERE source_type = 'synthetic'`; ahora devuelve 6 filas) | `02_reportes_cercanos_300m.sql` documenta "el reporte sintético más reciente" como origen pero no filtra por `source_type`; con reportes ciudadanos recientes lejos de los demás devuelve 0 filas, lo que en una demostración parece un fallo de PostGIS. | `Get-Content database\spatial_queries\02_reportes_cercanos_300m.sql -Raw -Encoding utf8 \| docker compose exec -T db psql -U jamundi -d jamundi` en la BD `jamundi` de desarrollo (reportes manuales de prueba presentes) → `(0 rows)`. Con un punto fijo (`ST_MakePoint(-76.5398,3.2595)`) la misma consulta devuelve 5 filas. | `database/spatial_queries/02_reportes_cercanos_300m.sql` (CTE `origen`: añadir `WHERE source_type = 'synthetic'` o usar punto fijo) |
| D-02 | Baja (cosmética) — **Resuelto** (" or " se reemplaza por ", ") | El mensaje 422 para valores de enum mezcla idiomas: `"Valor no válido; valores permitidos: 'nuevo', 'en_revision', 'asignado', 'atendido' or 'descartado'"` (el "or" viene de Pydantic). | `GET /api/v1/reports?status=foo` → 422 con ese `msg`. | `backend/app/core/errors.py` (rama `literal_error \| enum`, formateo de `ctx['expected']`) |

No se encontraron defectos de severidad media o alta en el alcance verificado. No se modificó código de `backend/app` ni pruebas existentes.

### 8.1 Fallas de robustez corregidas (QA, `tests/test_robustez.py`)

| ID | Severidad | Descripción | Corrección | Prueba |
|---|---|---|---|---|
| R-01 | Alta | NUL (` `) en `description`/`note`/`operator_name` → error de PostgreSQL → 500 | `clean_text` en los esquemas (quita NUL y controles; `operator_name` vacío → "operador") | `test_nul_y_control_en_descripcion_no_dan_500`, `test_solo_control_o_espacios_es_422`, `test_patch_con_nul_o_vacio_no_da_500` |
| R-02 | Media | `offset` enorme (> bigint) → 500 | Recorte en `list_reports` | `test_paginacion_y_filtros_de_borde` |
| R-03 | Media | Clasificaciones simultáneas notificaban dos veces (`previous_level` leído antes de Ollama); además la sesión quedaba con transacción abierta durante la llamada | Bloqueo `FOR UPDATE` en la fase de escritura, nivel previo leído bajo el bloqueo, `rollback()` antes de llamar a Ollama | `test_dos_clasificaciones_simultaneas_notifican_una_sola_vez`, `test_patch_durante_clasificacion_no_se_pisa` |
| R-04 | Media | El 500 salía sin cabeceras CORS | `CatchAllMiddleware` dentro de CORS | `test_500_lleva_cabeceras_cors_y_no_filtra_trazas` |
| R-05 | Media | Texto con `</reporte>` cerraba el delimitador del prompt | `<`/`>` neutralizados antes de enviar | `test_delimitador_del_prompt_no_se_puede_cerrar` |
| R-06 | Baja | Cuerpo con UTF-8 inválido → 400 en inglés; `NaN`/`Infinity` sin mensaje en español | Manejador 400→422 para cuerpo ilegible; mensaje `finite_number` | `test_cuerpo_con_utf8_invalido_es_422_no_400`, `test_nan_con_mensaje_en_espanol` |
| R-07 | Baja | `/health` con URL de Ollama inválida → 500 (solo capturaba `httpx.HTTPError`) | `except Exception`, timeout de conexión 1 s | `test_health_url_ollama_rara_no_da_500` |
| R-08 | Baja | Un error SQL podía volcar valores (descripciones) en el log | `hide_parameters=True` y `connect_timeout=5` en el engine | (inspección) |

## 9. Cómo repetir las verificaciones manuales

```powershell
# F1/F2/F3
git check-ignore -v backend/.env
git ls-files | Select-String -Pattern '\.env$'
git ls-files | ForEach-Object { Select-String -Path $_ -Pattern 'private_key|BEGIN (RSA |EC )?PRIVATE' -SimpleMatch:$false }
# B1 (BD vacía, jamundi_test_d)
cd backend
uv run alembic -x dburl=postgresql+psycopg://jamundi:jamundi_dev@localhost:5433/jamundi_test_d downgrade base
uv run alembic -x dburl=postgresql+psycopg://jamundi:jamundi_dev@localhost:5433/jamundi_test_d upgrade head
docker compose exec db psql -U jamundi -d jamundi_test_d -c "\dt"
```
