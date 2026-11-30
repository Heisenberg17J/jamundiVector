# Arquitectura del backend — JamundiEco-Vector

Documento de referencia para quien implemente el backend (Hejembert: API; Angelo: datos, PostGIS y Firebase). El contrato externo está en [api-contract.md](api-contract.md).

## 1. Decisiones (ADR breves)

| # | Decisión | Motivo |
|---|---|---|
| 1 | Rutas bajo `/api/v1`; el frontend cambia solo `NEXT_PUBLIC_API_URL` | Versionado sin romper el `lib/api.ts` de Emanuel |
| 2 | PostgreSQL 16 + PostGIS 3.4 en Docker (`postgis/postgis:16-3.4`), **puerto host 5433** | En la máquina de Hejembert ya hay un PostgreSQL 18 nativo en 5432 sin PostGIS |
| 3 | Ollama nativo (no en Docker), `llama3.2` | Ya instalado; evita descargar el modelo de nuevo |
| 4 | Python 3.12 + `uv`; FastAPI, SQLAlchemy 2 (sync), GeoAlchemy2, Alembic, psycopg 3, pydantic-settings, httpx, firebase-admin | Sincrónico es suficiente y más simple de probar |
| 5 | Clasificación desacoplada con `BackgroundTasks`; el `POST` responde 201 antes de llamar a Ollama | Ollama lento o caído no bloquea ni pierde reportes |
| 6 | FCM por tema `operadores`; sin tabla de tokens | Menos datos personales, menos tablas |
| 7 | Modo simulado de notificaciones si no hay credenciales; se registra en `notification_logs` con `mode='simulado'` | Honestidad: nunca se presenta como push real |
| 8 | Sectores (`neighborhoods`) son **geometrías de demostración** (`is_demo=true`) | No hay capa territorial verificada de Jamundí |
| 9 | Centro de demo `3.26, -76.54` (configurable con `DEMO_CENTER_LAT/LON`), marcado como ficticio y por verificar | Política de procedencia |

## 2. Estructura

```text
backend/
├── pyproject.toml            # uv
├── alembic.ini
├── alembic/versions/0001_initial.py
├── app/
│   ├── main.py               # crea FastAPI, CORS, manejadores de error, monta routers en /api/v1
│   ├── core/config.py        # Settings (pydantic-settings, lee .env)
│   ├── core/errors.py        # manejadores 422 (mensajes en español), 404/409, 500 genérico
│   ├── db/session.py         # engine, SessionLocal, get_db()
│   ├── models/               # SQLAlchemy + GeoAlchemy2
│   ├── schemas/              # Pydantic (espejo exacto del contrato)
│   ├── services/
│   │   ├── reports.py        # consultas, filtros, transiciones, geojson, nearby, dashboard
│   │   ├── priority.py       # regla de prioridad transparente
│   │   ├── ollama_client.py  # adaptador HTTP a Ollama
│   │   ├── classification.py # orquesta: Ollama → validar → guardar → prioridad → notificar
│   │   └── notifications.py  # adaptador FCM real / simulado + log
│   └── api/routes/           # health.py, reports.py, dashboard.py, geo.py, notifications.py
├── scripts/seed.py           # datos sintéticos reproducibles (semilla 42)
└── tests/
database/spatial_queries/     # consultas PostGIS demostrables (.sql)
docker-compose.yml            # solo servicio db
```

## 3. Modelo de datos (Alembic `0001_initial`)

- `CREATE EXTENSION IF NOT EXISTS postgis`.
- **neighborhoods**: `id uuid PK`, `name text NOT NULL`, `source_name text NOT NULL`, `source_date date NULL`, `is_demo bool NOT NULL DEFAULT true`, `geom geometry(Polygon,4326) NOT NULL` + índice GiST.
- **reports**: `id uuid PK`, `description text NOT NULL CHECK (char_length BETWEEN 10 AND 1000)`, `category text NULL CHECK IN (...)`, `status text NOT NULL DEFAULT 'nuevo' CHECK IN (...)`, `classification_status text NOT NULL DEFAULT 'pendiente' CHECK IN (...)`, `priority_score int NOT NULL DEFAULT 50 CHECK 0..100`, `priority_level text NOT NULL DEFAULT 'media' CHECK IN (...)`, `source_type text NOT NULL CHECK IN (...)`, `reported_at timestamptz NOT NULL`, `created_at timestamptz NOT NULL DEFAULT now()`, `updated_at timestamptz NOT NULL DEFAULT now()`, `geom geometry(Point,4326) NOT NULL`, `neighborhood_id uuid NULL FK → neighborhoods ON DELETE SET NULL`. Índices: GiST(geom), btree(status), btree(created_at DESC).
- **classifications**: `id uuid PK`, `report_id uuid FK → reports ON DELETE CASCADE`, `model_name text NOT NULL`, `category text NULL`, `factors jsonb NOT NULL DEFAULT '[]'`, `suggested_priority text NULL`, `justification text NULL`, `is_valid bool NOT NULL`, `raw_response text NULL` (máx. 4000 caracteres guardados), `created_at timestamptz DEFAULT now()`. Índice (report_id, created_at DESC).
- **interventions** (historial): `id uuid PK`, `report_id FK CASCADE`, `from_status`, `to_status`, `note text NOT NULL DEFAULT ''`, `operator_name text NOT NULL DEFAULT 'operador'`, `created_at`.
- **notification_logs**: `id uuid PK`, `report_id uuid NULL FK SET NULL`, `kind text` (`test`, `subscribe`, `high_priority`), `mode text CHECK IN ('real','simulado')`, `result text CHECK IN ('enviada','fallida','simulada')`, `error_detail text NULL`, `created_at`.
- **report_photos** (v1.1, migración `0002`): `id uuid PK`, `report_id uuid NOT NULL UNIQUE FK → reports ON DELETE CASCADE` (una foto por reporte), `file_name text NOT NULL` (siempre `{report_id}.webp`), `content_type text NOT NULL DEFAULT 'image/webp'`, `size_bytes int`, `width int`, `height int`, `created_at timestamptz DEFAULT now()`. El archivo vive en `UPLOAD_DIR` (`backend/uploads/`, fuera de git); se re-codifica a WebP ≤ 1600 px sin EXIF/GPS (`services/photos.py`).

`latitude/longitude` del contrato se derivan con `ST_Y(geom)` / `ST_X(geom)`. Se guarda siempre como `ST_SetSRID(ST_MakePoint(lon, lat), 4326)`.

## 4. Regla de prioridad (transparente, de demostración)

```
base  = { baja: 25, media: 55, alta: 85 }[suggested_priority]  si hay clasificación válida
      = 50                                                      si no
bonus = min(15, 5 × vecinos)   vecinos = reportes a ≤ 300 m (ST_DWithin geography),
                                excluye el propio y los 'descartado'
score = clamp(base + bonus, 0, 100)
level = alta si score ≥ 70; media si score ≥ 40; baja en otro caso
```

Es una regla operativa para ordenar la revisión, **no** un modelo validado ni una probabilidad de contagio.

## 5. Interfaces internas (no cambiar firmas sin avisar al orquestador)

```python
# app/services/priority.py
def compute_priority(suggested_priority: str | None, neighbors: int) -> tuple[int, str]: ...

# app/services/ollama_client.py
class ClassificationOutput(BaseModel):         # validación estricta de la salida del LLM
    category: Literal['recipiente_con_agua','llantas','residuos','canal_o_charco','otro']
    observed_factors: list[str]                # ≤5, cada uno ≤60 (se recortan/descartan los excedentes)
    suggested_priority: Literal['baja','media','alta']
    justification: str                         # ≤300
class OllamaUnavailable(Exception): ...
class OllamaInvalidOutput(Exception):          # lleva .raw (texto recibido)
    raw: str
class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout_s: float, transport: httpx.BaseTransport | None = None): ...
    def classify(self, description: str) -> tuple[ClassificationOutput, str]: ...   # (salida, raw)
    def ping(self) -> bool: ...

# app/services/classification.py
def classify_report(report_id: uuid.UUID) -> None:
    """Abre su PROPIA sesión (SessionLocal). Nunca lanza excepciones: todo fallo
    termina en classification_status='fallida' + fila en classifications con is_valid=false."""
def get_ollama_client() -> OllamaClient: ...   # fábrica, sobreescribible en pruebas

# app/services/notifications.py
class NotificationService:
    mode: Literal['real','simulado']
    def send_test(self, db) -> dict: ...                         # {mode, result, detail}
    def subscribe(self, db, token: str) -> bool: ...                 # False si FCM rechazó el token
    def notify_high_priority(self, db, report_id) -> None: ...   # nunca lanza; registra en notification_logs
def get_notification_service() -> NotificationService: ...
```

Flujo de `classify_report`: cargar reporte → `OllamaClient.classify` → guardar `classifications` (válida o no) → si válida: `classification_status='clasificado'` y, si `reports.category` es null, se llena con la sugerida → contar vecinos → `compute_priority` → actualizar score/level → si el nivel pasó a `alta`, `notify_high_priority`. Fallo de red/timeout/salida inválida → `fallida`, prioridad con base 50.

## 6. Variables de entorno (`backend/.env.example`)

```
DATABASE_URL=postgresql+psycopg://jamundi:jamundi_dev@localhost:5433/jamundi
TEST_DATABASE_URL=postgresql+psycopg://jamundi:jamundi_dev@localhost:5433/jamundi_test
CORS_ORIGINS=http://localhost:3000
OLLAMA_ENABLED=true
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
OLLAMA_TIMEOUT_S=60
FIREBASE_CREDENTIALS_PATH=            # vacío = modo simulado. Ruta a JSON de cuenta de servicio FUERA del repo
FCM_TOPIC=operadores
DEMO_CENTER_LAT=3.26
DEMO_CENTER_LON=-76.54
```

Puertos: frontend 3000, API 8000, PostGIS 5433 (host), Ollama 11434.
