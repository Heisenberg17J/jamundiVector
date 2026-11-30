# JamundiEco-Vector

Prototipo **académico** de vigilancia ambiental comunitaria: la ciudadanía reporta posibles criaderos de mosquitos
(llantas, recipientes con agua, charcos, residuos) en Jamundí (Valle del Cauca, Colombia) y un operador los revisa,
prioriza y da seguimiento. Proyecto de la asignatura Base de Datos II (6.º semestre, Ingeniería de Sistemas).

## Qué es y qué NO es

**Es** una demostración de: API REST (FastAPI), base de datos espacial (PostgreSQL + PostGIS), clasificación asistida
de textos con un modelo local (Ollama, `llama3.2`) y notificaciones push (Firebase Cloud Messaging, simuladas por defecto).

**No es**:

- No diagnostica enfermedades ni confirma casos de dengue, zika o chikungunya.
- No predice brotes ni calcula probabilidad de contagio. La "prioridad" es una regla operativa transparente para ordenar
  la revisión (ver [architecture.md](docs/architecture.md), sección 4), no un modelo validado.
- No sustituye a SIVIGILA ni a la vigilancia epidemiológica oficial de las autoridades de salud.
- No usa datos reales: los 24 reportes de demostración son **sintéticos**, y los sectores y el centro del mapa son
  **ficticios** (ver [data-provenance.md](docs/data-provenance.md)).

## Arquitectura (resumen)

```text
Frontend Next.js (:3000) ──HTTP/JSON──> FastAPI (:8000, /api/v1) ──SQL──> PostgreSQL 16 + PostGIS 3.4 (Docker, :5433)
                                              ├──HTTP──> Ollama nativo (:11434, llama3.2)   (segundo plano)
                                              └──────> Firebase Cloud Messaging o modo simulado
```

- Contrato de la API (congelado v1): [docs/api-contract.md](docs/api-contract.md)
- Arquitectura y decisiones: [docs/architecture.md](docs/architecture.md)
- Prompt y pruebas de Ollama: [docs/ollama-prompt.md](docs/ollama-prompt.md)
- Activar notificaciones reales: [docs/firebase-setup.md](docs/firebase-setup.md)
- Procedencia de los datos: [docs/data-provenance.md](docs/data-provenance.md)
- Guion de demostración: [docs/demo-script.md](docs/demo-script.md)
- Plan de pruebas y defectos: [docs/test-plan.md](docs/test-plan.md)
- Limitaciones conocidas: [docs/known-limitations.md](docs/known-limitations.md)

## Requisitos

| Herramienta | Versión / nota |
|---|---|
| Docker Desktop | Para PostgreSQL + PostGIS (`docker compose`) |
| Python 3.12 y [uv](https://docs.astral.sh/uv/) | Backend |
| Node.js 20+ | Frontend y servidor simulado (`mock/`) |
| [Ollama](https://ollama.com) | Opcional pero recomendado. Después de instalarlo: `ollama pull llama3.2` |

## Arranque desde cero (Windows / PowerShell)

Desde la raíz del repositorio:

```powershell
# 1. Base de datos (PostGIS en el puerto 5433 del host)
docker compose up -d

# 2. Backend
cd backend
copy .env.example .env          # ajuste valores solo si lo necesita; .env no se versiona
uv sync
uv run alembic upgrade head     # crea PostGIS y las 5 tablas
uv run python -m scripts.seed --reset   # 24 reportes sintéticos + 2 sectores demo (semilla 42)

# 3. API
uv run uvicorn app.main:app --reload --port 8000
```

Abra <http://localhost:8000/docs> (Swagger) y compruebe <http://localhost:8000/api/v1/health>.
Ejemplo esperado: `{"api":"ok","database":"ok","ollama":"ok","notifications":"simulado"}`.

Ollama (en otra terminal, si no corre como servicio): `ollama serve`. Si no está disponible, la API sigue funcionando:
los reportes se guardan y su clasificación queda `fallida` (ver solución de problemas).

## Pruebas

Las pruebas usan una base aparte (`jamundi_test`), nunca la de desarrollo:

```powershell
cd backend
$env:TEST_DATABASE_URL = 'postgresql+psycopg://jamundi:jamundi_dev@localhost:5433/jamundi_test'
uv run pytest -q                              # todo (las pruebas en vivo se saltan si Ollama no responde)
uv run pytest -q tests/test_ollama_live.py -s # solo las 3 en vivo contra Ollama (~35 s)
uv run pytest -q tests/test_contract_shapes.py # forma exacta del contrato
```

Comparar el contrato real contra el servidor simulado (comparten el puerto 8000, se ejecutan uno tras otro):

```powershell
# Con el mock corriendo en :8000:
uv run python -m scripts.contract_check --capture-mock $env:TEMP\mock_capture.json --mock http://localhost:8000
# Detenga el mock, arranque la API real en :8000 y luego:
uv run python -m scripts.contract_check --mock-json $env:TEMP\mock_capture.json --real http://localhost:8000/api/v1
```

## Frontend (Next.js)

Con la API corriendo en el puerto 8000:

```powershell
cd frontend
copy .env.example .env.local     # NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
npm ci
npm run dev                      # http://localhost:3000
```

Rutas: `/` (portada ciudadana), `/reportar` (formulario), `/panel` (resumen), `/panel/mapa`, `/panel/reportes`,
`/panel/reportes/{id}`. La dirección visual está en [design-direction.md](docs/design-direction.md). Los registros de
demostración (`source_type = synthetic`) se marcan con la etiqueta «Demo».

El backend permite CORS solo para los orígenes de `CORS_ORIGINS` (por defecto `http://localhost:3000`).

**Sin backend**: el servidor simulado `mock/mock-server.mjs` implementa el mismo contrato con datos sintéticos en memoria:

```powershell
cd mock
npm install
node mock-server.mjs            # http://localhost:8000 (sin prefijo /api/v1)
# en el frontend: NEXT_PUBLIC_API_URL=http://localhost:8000
```

El mock y la API real usan ambos el puerto 8000: no los ejecute a la vez. Las diferencias aceptadas entre ambos están
en [api-contract.md](docs/api-contract.md) (prefijo `/api/v1`, `notifications` en `/health`, `source_name` en sectores,
`result: "simulada"` en la notificación de prueba, `classify` responde 202).

## Nota sobre el puerto 5433

PostgreSQL en Docker se publica en el puerto **5433** del host porque el 5432 puede estar ocupado por un PostgreSQL
instalado de forma nativa (en la máquina de desarrollo hay uno sin PostGIS). Si en su equipo el 5432 está libre y
prefiere usarlo, cambie el mapeo en `docker-compose.yml` y las URLs en `backend/.env`.

## Solución de problemas

| Síntoma | Causa y solución |
|---|---|
| `/health` devuelve `"database": "error"` o la API no arranca | Docker apagado o el contenedor no está sano: `docker compose ps`, `docker compose up -d`. Compruebe que el puerto 5433 es el de `DATABASE_URL`. |
| `"ollama": "no_disponible"` y los reportes quedan en clasificación `fallida` | Ollama apagado o modelo no descargado: `ollama serve` y `ollama pull llama3.2`. El reporte **se conserva** (prioridad base 50 + vecinos); puede reintentarse con `POST /api/v1/reports/{id}/classify`. Con `OLLAMA_ENABLED=false` ocurre lo mismo a propósito. |
| La clasificación tarda 10–15 s | Normal en CPU (la primera llamada incluye la carga del modelo). Ver [known-limitations.md](docs/known-limitations.md). |
| `Address already in use` / puerto 8000 ocupado | Hay otro proceso (p. ej. el mock). Ciérrelo: `Get-NetTCPConnection -LocalPort 8000 -State Listen` y `Stop-Process -Id <PID>`, o use `--port 8001` (y cambie `NEXT_PUBLIC_API_URL`). |
| El navegador bloquea las peticiones (CORS) | El origen del frontend no está en `CORS_ORIGINS` de `backend/.env` (lista separada por comas). Reinicie la API tras cambiarlo. Los errores 500 sí incluyen cabeceras CORS; revise el log de la API para ver la traza. |
| Las pruebas fallan con "database jamundi_test does not exist" | Las bases `jamundi_test*` se crean solo al **inicializar el volumen** (`database/init/01-test-db.sql`). Si el volumen es anterior: `docker compose down -v` (borra TODOS los datos) y repita el arranque desde el paso 1. |
| `alembic upgrade head` falla por conexión | Mismo origen que el primer síntoma: base de datos no disponible o URL incorrecta en `.env`. |

## Estructura del repositorio

```text
JamundiEco-Vector/
├── README.md
├── docker-compose.yml         # solo PostgreSQL + PostGIS (host :5433)
├── backend/                   # FastAPI (app/), Alembic (alembic/), semilla y verificación (scripts/), pruebas (tests/)
├── database/
│   ├── init/                  # crea las bases jamundi_test* al inicializar el volumen
│   └── spatial_queries/       # consultas PostGIS demostrables (.sql)
├── mock/                      # servidor simulado para desarrollar el frontend (Express)
├── docs/                      # contrato, arquitectura, Firebase, Ollama, procedencia, demo, pruebas, limitaciones
└── frontend/                  # Next.js 15 (App Router), Leaflet, SWR, lucide-react, sonner
```

## Equipo y responsabilidades

| Integrante | Responsabilidad |
|---|---|
| Hejembert | Backend y API (FastAPI, servicios, Ollama, pruebas) |
| Angelo | Datos, PostgreSQL/PostGIS y Firebase (FCM real) |
| Emanuel | Frontend (Next.js) e integración con el contrato |
