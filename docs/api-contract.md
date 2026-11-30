# Contrato de la API — JamundiEco-Vector

**Estado:** congelado v1 (23-nov-2026). Cualquier cambio se anuncia a los tres integrantes y se actualiza aquí, en `backend/app/schemas/` y en `frontend/lib/types.ts`.

Este contrato es **el mismo** de la guía de frontend de Emanuel y de `mock/mock-server.mjs`. La única diferencia es el prefijo:

| Entorno | `NEXT_PUBLIC_API_URL` |
|---|---|
| Servidor simulado | `http://localhost:8000` |
| Backend real (FastAPI) | `http://localhost:8000/api/v1` |

Como `lib/api.ts` construye `${BASE}${path}`, el frontend solo cambia esa variable.

## 1. Convenciones

- JSON UTF-8. Fechas ISO 8601 **con zona horaria** (`2026-11-23T14:30:00Z`). UUID como texto.
- Coordenadas WGS 84 (SRID 4326). En JSON plano: `latitude`, `longitude`. En GeoJSON: `[longitud, latitud]`.
- CORS: orígenes de `CORS_ORIGINS` (por defecto `http://localhost:3000`).

## 2. Valores permitidos

| Campo | Valores |
|---|---|
| `status` | `nuevo`, `en_revision`, `asignado`, `atendido`, `descartado` |
| `priority_level` | `baja`, `media`, `alta` |
| `source_type` | `synthetic`, `citizen_report` |
| `category` | `recipiente_con_agua`, `llantas`, `residuos`, `canal_o_charco`, `otro` o `null` |
| `classification_status` | `pendiente`, `clasificado`, `fallida` |

Transiciones de estado (cualquier otra → **409**):

| Actual | Siguientes |
|---|---|
| `nuevo` | `en_revision`, `descartado` |
| `en_revision` | `asignado`, `descartado` |
| `asignado` | `atendido`, `en_revision` |
| `atendido` | — (final) |
| `descartado` | — (final) |

## 3. Modelos

```ts
interface Classification {
  category: string;            // uno de los valores de category
  observed_factors: string[];  // 0..5 elementos, cada uno ≤ 60 caracteres
  suggested_priority: 'baja' | 'media' | 'alta';
  justification: string;       // ≤ 300 caracteres
  is_valid: boolean;           // false = la salida del modelo no pasó validación
}

interface Report {
  id: string;
  description: string;
  category: Category | null;
  status: ReportStatus;
  classification_status: ClassificationStatus;
  priority_score: number;      // entero 0..100
  priority_level: PriorityLevel;
  source_type: SourceType;
  reported_at: string;
  created_at: string;
  latitude: number;
  longitude: number;
  neighborhood_id: string | null;
  classification: Classification | null;  // último intento de clasificación
}

interface StatusChange { from_status; to_status; note: string; operator_name: string; created_at: string }
interface ReportDetail extends Report { history: StatusChange[] }   // más antiguo → más reciente
interface Paginated<T> { items: T[]; total: number; limit: number; offset: number }

interface DashboardSummary {
  total: number;
  by_status: Record<ReportStatus, number>;     // siempre las 5 claves, aunque valgan 0
  by_priority: Record<PriorityLevel, number>;  // siempre las 3 claves
  pending: number;        // nuevo + en_revision
  attended: number;       // atendido
  synthetic_count: number;
  citizen_count: number;
  generated_at: string;
}

interface CreateReportInput {
  description: string;          // tras quitar espacios: 10..1000 caracteres
  category?: Category | null;
  reported_at?: string;         // si falta: ahora. No se aceptan fechas futuras (> ahora + 5 min)
  latitude: number;             // -90..90
  longitude: number;            // -180..180
}
```

## 4. Endpoints (todos bajo `/api/v1`)

| Método y ruta | Entrada | Respuesta |
|---|---|---|
| `GET /health` | — | `200 { api: "ok", database: "ok"\|"error", ollama: "ok"\|"no_disponible"\|"deshabilitado", notifications: "real"\|"simulado" }` |
| `POST /reports` | `CreateReportInput` | `201 Report` (`status=nuevo`, `classification_status=pendiente`, `source_type=citizen_report`). La clasificación corre en segundo plano. |
| `GET /reports` | query: `status`, `priority_level`, `source_type`, `category`, `date_from`, `date_to` (sobre `reported_at`), `limit` (def. 50, máx. 200), `offset` (def. 0) | `200 Paginated<Report>`, más recientes primero (`created_at DESC`) |
| `GET /reports/{id}` | — | `200 ReportDetail` o `404` |
| `PATCH /reports/{id}/status` | `{ to_status, note?: string ≤500, operator_name?: string ≤80 (def. "operador") }` | `200 ReportDetail`, `404`, `409` transición no permitida, `422` valor inválido |
| `POST /reports/{id}/classify` | — | `202 Report` con `classification_status=pendiente`; reintenta en segundo plano. `404` si no existe |
| `DELETE /reports/{id}` | — | `204`; `409` si `source_type != synthetic`; `404` |
| `GET /reports/geojson` | mismos filtros que la lista, sin paginación (máx. 5000) | `200 FeatureCollection` de `Point` |
| `GET /reports/{id}/nearby` | query `radius_m` (def. 300, 1..5000) | `200 Report[]` dentro del radio (PostGIS `ST_DWithin` sobre `geography`), excluye el propio, ordenados por distancia. `404` |
| `GET /dashboard/summary` | — | `200 DashboardSummary` (calculado en SQL) |
| `GET /neighborhoods` | — | `200 FeatureCollection` de `Polygon`; `properties: { id, name, is_demo, source_name }` |
| `POST /notifications/subscribe` | `{ token: string }` | `204` (modo real: suscribe el token al tema `operadores`; modo simulado: solo registra el intento). `422` si falta token. `502` si FCM rechaza la suscripción |
| `POST /notifications/test` | — | `200 { mode: "real"\|"simulado", result: "enviada"\|"fallida"\|"simulada", detail: string }` |

> Nota para Emanuel: el simulado devuelve `result: "enviada"` en modo simulado; el backend real devuelve `result: "simulada"`. La interfaz debe guiarse por `mode`, como dice la guía.

**Cambio aditivo (30-nov):** las propiedades del GeoJSON de reportes incluyen `reported_at`.

**Cambio frente al simulado:** `POST /reports/{id}/classify` responde `202` (no `200`) con el reporte en `pendiente`; la pantalla de detalle ya consulta cada 3 s mientras esté pendiente.

### GeoJSON de reportes

```json
{ "type": "FeatureCollection",
  "features": [{
    "type": "Feature",
    "geometry": { "type": "Point", "coordinates": [-76.54, 3.26] },
    "properties": { "id": "…", "status": "nuevo", "priority_level": "media",
                    "source_type": "synthetic", "category": "llantas", "description": "…",
                    "reported_at": "2026-11-23T14:30:00+00:00" } }] }
```

## 5. Errores

- **422** (validación, formato FastAPI): `{ "detail": [ { "loc": ["body", "description"], "msg": "…en español…", "type": "…" } ] }`. `loc[1]` es el campo.
- **404 / 409**: `{ "detail": "texto legible en español" }`. Un `id` que no es UUID válido responde **404**, no 422.
- **500**: `{ "detail": "Error interno del servidor" }` — nunca trazas ni secretos.

## 6. Ejemplos

`POST /api/v1/reports`
```json
{ "description": "Llantas con agua acumulada detrás de la cancha", "category": "llantas",
  "latitude": 3.2612, "longitude": -76.5401 }
```
`201`
```json
{ "id": "6f1c…", "description": "Llantas con agua acumulada detrás de la cancha", "category": "llantas",
  "status": "nuevo", "classification_status": "pendiente", "priority_score": 50, "priority_level": "media",
  "source_type": "citizen_report", "reported_at": "2026-11-23T14:30:00Z", "created_at": "2026-11-23T14:30:00Z",
  "latitude": 3.2612, "longitude": -76.5401, "neighborhood_id": null, "classification": null }
```
`PATCH /api/v1/reports/6f1c…/status` con `{ "to_status": "atendido" }` sobre un reporte `nuevo` → `409 { "detail": "Transición no permitida: nuevo -> atendido" }`.

## 7. Foto opcional del reporte (v1.1, 30-nov, cambio aditivo)

Una foto por reporte, opcional. El `POST /reports` (JSON) no cambia: la foto se sube después con su propio endpoint.

| Método y ruta | Entrada | Respuesta |
|---|---|---|
| `POST /reports/{id}/photo` | `multipart/form-data`, campo `file`: JPEG, PNG o WebP, ≤ 5 MB | `201 Report` con `photo_url`. Reemplaza la foto anterior si existía. `404` si el reporte no existe; `422` (`loc: ["body","file"]`) si falta, no es imagen válida, tipo no permitido o supera 5 MB |
| `GET /reports/{id}/photo` | — | `200 image/webp`; `404` si el reporte no existe o no tiene foto |

- `Report` (y `ReportDetail`) añade `photo_url: string \| null`, **relativo a la base de la API** (p. ej. `"/reports/6f1c…/photo"`); el frontend lo usa como `${NEXT_PUBLIC_API_URL}${photo_url}`.
- El servidor **re-codifica** la imagen a WebP (lado mayor ≤ 1600 px), aplica la orientación EXIF y **elimina todos los metadatos** (incluida la ubicación GPS de la cámara) por privacidad.
- Los archivos viven en `backend/uploads/` (fuera de git); los metadatos en la tabla `report_photos` (migración `0002`). Borrar un reporte borra su foto.
- La foto no se envía a la IA ni aparece en la portada pública ni en las notificaciones.
