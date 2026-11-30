# JamundiEco-Vector — Funcionamiento de la aplicación

Prototipo académico de **vigilancia ambiental comunitaria**: la ciudadanía reporta posibles criaderos de mosquitos en Jamundí, una IA local sugiere categoría y prioridad, y un operador de la secretaría ambiental decide y da seguimiento.

> Los diagramas están en Mermaid (fuente en [`diagramas/`](diagramas/), imágenes compiladas `.png` al lado). La presentación de la app usa estas mismas imágenes.

## 1. Para qué sirve

| Capacidad | Qué resuelve |
|---|---|
| **Registrar** | Un reporte con descripción, tipo de lugar, punto en el mapa y foto opcional, en vez de un mensaje suelto sin ubicación. |
| **Priorizar** | La IA sugiere categoría y prioridad; PostGIS suma la concentración de reportes cercanos. |
| **Dar seguimiento** | Cola de atención, estados con historial, mapa y avisos push de los casos urgentes. |

**No hace:** diagnosticar personas, confirmar focos o enfermedades, predecir casos ni reemplazar a SIVIGILA o a las autoridades de salud. Lo que muestra es la *prioridad del reporte*, no una probabilidad de contagio.

## 2. Arquitectura

![Arquitectura](diagramas/01-arquitectura.png)

| Componente | Tecnología | Responsabilidad |
|---|---|---|
| Interfaz | Next.js 15 + TypeScript, Leaflet, SWR | Portada, formulario, panel, mapa y detalle. Solo habla con la API. |
| API | FastAPI + Pydantic (`/api/v1`) | Validación, reglas, prioridad; único que toca datos, IA y avisos. |
| Datos | PostgreSQL 16 + PostGIS 3.4 (Docker, :5433) | Fuente única de verdad; geometrías y consultas espaciales. |
| IA | Ollama + llama3.2 (local, :11434) | Clasificación del texto en JSON validado. |
| Avisos | Firebase Cloud Messaging | Push al tema `operadores` cuando un caso pasa a prioridad alta. |
| Fotos | Pillow + carpeta `backend/uploads/` | Re-codificación a WebP sin metadatos. |

## 3. Flujo de un reporte

![Crear reporte](diagramas/02-crear-reporte.png)

1. El formulario envía `POST /reports`. FastAPI valida (422 con el campo exacto si algo falla).
2. Se guarda con su punto `SRID 4326` y su zona (`ST_Within`); responde **201** de inmediato.
3. Si hay foto, se sube con `POST /reports/{id}/photo`.
4. En segundo plano, Ollama clasifica; se recalcula la prioridad y, si pasa a alta, se avisa por FCM.
5. Si Ollama o Firebase fallan, el reporte **no se pierde**: queda para revisión manual.

## 4. La IA

![Clasificación con IA](diagramas/05-clasificacion-ia.png)

- **Local:** corre en el mismo equipo; el texto no sale a internet.
- **Resistente a inyección:** el texto ciudadano va entre `<reporte>…</reporte>` (con `<` y `>` neutralizados) y se trata como dato.
- **Validada:** salida forzada a un esquema JSON; categoría y prioridad deben estar en listas cerradas, si no, se descarta.
- **Revisable:** se muestra como «Sugerencia de la IA, pendiente de revisión humana»; se puede reintentar.

**Regla de prioridad** (transparente, no es un modelo validado):

```
base  = baja 25 · media 55 · alta 85   (50 si no hay clasificación válida)
bonus = +5 por cada reporte a ≤ 300 m (ST_DWithin), máximo +15
nivel = alta ≥ 70 · media ≥ 40 · baja < 40
```

## 5. Datos

![Modelo de datos](diagramas/04-modelo-datos.png)

| Tabla | Guarda |
|---|---|
| `reports` | El reporte, su estado, prioridad, origen (`synthetic` / `citizen_report`) y punto PostGIS. |
| `classifications` | Cada intento de la IA, válido o no, con la respuesta cruda. |
| `interventions` | Historial de cambios de estado con nota y operador. |
| `report_photos` | Metadatos de la foto (el archivo vive en `backend/uploads/`). |
| `notification_logs` | Cada intento de aviso: real o simulado, enviado o fallido. |
| `neighborhoods` | Zonas de referencia (ficticias, `is_demo = true`). |

Consultas espaciales demostrables en [`database/spatial_queries/`](../database/spatial_queries/): `ST_Within`, `ST_DWithin` y `ST_ClusterDBSCAN`.

## 6. Seguimiento

![Estados](diagramas/03-estados.png)

El backend rechaza transiciones incoherentes (**409**). Cada cambio queda en el historial. `atendido` y `descartado` son finales.

## 7. Avisos push

![Notificaciones](diagramas/06-notificaciones.png)

- El operador pulsa **«Activar avisos»**; el navegador se suscribe al tema `operadores` (el token no se guarda).
- El aviso dice solo «Un reporte requiere revisión prioritaria» y enlaza al reporte: sin descripción ni datos personales.
- El backend se autentica con las credenciales de `gcloud` (sin archivo de clave). Sin configuración, funciona en **modo simulado** y lo indica.

## 8. Foto opcional y privacidad

JPEG, PNG o WebP hasta 5 MB. El servidor corrige la orientación, reduce a 1600 px, guarda WebP y **elimina todos los metadatos** (incluida la ubicación GPS). La foto no aparece en la portada pública, ni en los avisos, ni se envía a la IA.

## 9. Pantallas

| Ruta | Para quién | Qué muestra |
|---|---|---|
| `/` | Ciudadanía | Portada, dónde se crían, «Tapa, voltea y limpia», mapa público |
| `/prevencion` | Ciudadanía | Infografías de criaderos y enfermedades |
| `/reportar` | Ciudadanía | Formulario con tipo de lugar ilustrado, mapa y foto |
| `/panel` | Operador | Cifras, distribución y cola de atención |
| `/panel/mapa` | Operador | Mapa con filtros y zonas de referencia |
| `/panel/reportes` | Operador | Lista filtrable, paginada y exportable a CSV |
| `/panel/reportes/{id}` | Operador | Clasificación, estado, ubicación, foto, historial |
| `/panel/reportar` | Operador | El mismo formulario dentro del panel |

Capturas en [`capturas/`](capturas/).

## 10. Datos de demostración

24 reportes **sintéticos** reproducibles (semilla 42, `source_type = synthetic`), con la etiqueta «Demo» en la interfaz y borde punteado en el mapa. Zonas ficticias de referencia. Ninguna estadística epidemiológica. Ver [data-provenance.md](data-provenance.md).

## 11. Calidad

- **194 pruebas** del backend (PostGIS real, Ollama en vivo, Firebase con mocks), `ruff` y `tsc` sin errores, `next build` correcto.
- 8 fallas de robustez encontradas y corregidas, cada una con su prueba ([test-plan.md](test-plan.md)).
- Sin secretos en git; CORS limitado; errores 500 sin trazas.

## 12. Ejecutar en local

```powershell
docker compose up -d
cd backend; uv sync; uv run alembic upgrade head; uv run python -m scripts.seed --reset
uv run uvicorn app.main:app --port 8000
cd ..\frontend; npm ci; npm run dev
```

Portada `http://localhost:3000` · Panel `http://localhost:3000/panel` · API `http://localhost:8000/docs`. Detalles en el [README](../README.md); límites en [known-limitations.md](known-limitations.md).
