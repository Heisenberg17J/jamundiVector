// Servidor simulado de JamundiEco-Vector para desarrollar el frontend sin backend.
// Uso: npm i express && node mock-server.mjs   ->  http://localhost:8000
// TODOS los datos son SINTÉTICOS y las coordenadas son FICTICIAS (centro configurable).
import express from 'express';
import { randomUUID } from 'node:crypto';

const CENTER = {
  lat: Number(process.env.DEMO_CENTER_LAT ?? 3.26),   // ficticio, por verificar en un mapa
  lon: Number(process.env.DEMO_CENTER_LON ?? -76.54),
};
const TRANSITIONS = {
  nuevo: ['en_revision', 'descartado'],
  en_revision: ['asignado', 'descartado'],
  asignado: ['atendido', 'en_revision'],
  atendido: [],
  descartado: [],
};
const CATEGORIES = ['recipiente_con_agua', 'llantas', 'residuos', 'canal_o_charco', 'otro'];
const PRIORITIES = ['baja', 'media', 'alta'];
const SCORE = { baja: 25, media: 55, alta: 85 };

// Generador pseudoaleatorio con semilla fija: siempre los mismos datos.
function rng(seed) {
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rand = rng(42);
const pick = (a) => a[Math.floor(rand() * a.length)];
const TEXTS = {
  recipiente_con_agua: 'Recipientes con agua acumulada en un patio (dato simulado).',
  llantas: 'Llantas con agua acumulada detrás de un lote (dato simulado).',
  residuos: 'Residuos y envases que retienen agua de lluvia (dato simulado).',
  canal_o_charco: 'Charco estancado junto a un canal de drenaje (dato simulado).',
  otro: 'Objeto que acumula agua, requiere revisión (dato simulado).',
};

const reports = [];
const history = new Map(); // id -> [{from_status,to_status,note,operator_name,created_at}]

function makeClassification(category, priority, valid = true) {
  return {
    category, observed_factors: ['agua acumulada'], suggested_priority: priority,
    justification: 'Clasificación simulada para pruebas del frontend.', is_valid: valid,
  };
}
for (let i = 0; i < 24; i++) {
  const category = pick(CATEGORIES);
  const priority = pick(PRIORITIES);
  const cluster = i % 3; // tres focos de concentración ficticios
  const status = pick(['nuevo', 'nuevo', 'en_revision', 'asignado', 'atendido', 'descartado']);
  const created = new Date(Date.now() - Math.floor(rand() * 14) * 86400000).toISOString();
  const id = randomUUID();
  reports.push({
    id, description: TEXTS[category], category, status,
    classification_status: 'clasificado', priority_score: SCORE[priority] + Math.floor(rand() * 10),
    priority_level: priority, source_type: 'synthetic', reported_at: created, created_at: created,
    latitude: CENTER.lat + (cluster - 1) * 0.01 + (rand() - 0.5) * 0.004,
    longitude: CENTER.lon + (cluster - 1) * 0.008 + (rand() - 0.5) * 0.004,
    neighborhood_id: null, classification: makeClassification(category, priority),
  });
  history.set(id, []);
}

const app = express();
app.use(express.json());
app.use((req, res, next) => {
  res.set({
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET,POST,PATCH,DELETE,OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
  });
  if (req.method === 'OPTIONS') return res.sendStatus(204);
  next();
});
const err422 = (res, field, msg) =>
  res.status(422).json({ detail: [{ loc: ['body', field], msg, type: 'value_error' }] });

function filtered(q) {
  return reports.filter((r) =>
    (!q.status || r.status === q.status) &&
    (!q.priority_level || r.priority_level === q.priority_level) &&
    (!q.source_type || r.source_type === q.source_type) &&
    (!q.category || r.category === q.category) &&
    (!q.date_from || r.reported_at >= q.date_from) &&
    (!q.date_to || r.reported_at <= q.date_to));
}
const sorted = (l) => [...l].sort((a, b) => b.created_at.localeCompare(a.created_at));

app.get('/health', (_q, res) => res.json({ api: 'ok', database: 'ok', ollama: 'simulado' }));

app.get('/reports/geojson', (req, res) => res.json({
  type: 'FeatureCollection',
  features: filtered(req.query).map((r) => ({
    type: 'Feature',
    geometry: { type: 'Point', coordinates: [r.longitude, r.latitude] }, // GeoJSON = [lon, lat]
    properties: { id: r.id, status: r.status, priority_level: r.priority_level,
                  source_type: r.source_type, category: r.category, description: r.description },
  })),
}));

app.get('/reports', (req, res) => {
  const limit = Math.min(Number(req.query.limit ?? 50), 200);
  const offset = Number(req.query.offset ?? 0);
  const all = sorted(filtered(req.query));
  res.json({ items: all.slice(offset, offset + limit), total: all.length, limit, offset });
});

app.post('/reports', (req, res) => {
  const { description, category, reported_at, latitude, longitude } = req.body ?? {};
  if (typeof description !== 'string' || description.trim().length < 10 || description.length > 1000)
    return err422(res, 'description', 'La descripción debe tener entre 10 y 1000 caracteres');
  if (category != null && !CATEGORIES.includes(category)) return err422(res, 'category', 'Categoría no válida');
  if (typeof latitude !== 'number' || latitude < -90 || latitude > 90) return err422(res, 'latitude', 'Latitud fuera de rango');
  if (typeof longitude !== 'number' || longitude < -180 || longitude > 180) return err422(res, 'longitude', 'Longitud fuera de rango');
  const now = new Date().toISOString();
  const r = {
    id: randomUUID(), description: description.trim(), category: category ?? null, status: 'nuevo',
    classification_status: 'pendiente', priority_score: 50, priority_level: 'media',
    source_type: 'citizen_report', reported_at: reported_at ?? now, created_at: now,
    latitude, longitude, neighborhood_id: null, classification: null,
  };
  reports.push(r); history.set(r.id, []);
  setTimeout(() => { // simula la clasificación asíncrona de Ollama (3 s)
    const p = pick(PRIORITIES);
    r.classification = makeClassification(r.category ?? 'otro', p);
    r.classification_status = 'clasificado'; r.priority_level = p; r.priority_score = SCORE[p];
  }, 3000);
  res.status(201).json(r);
});

app.get('/reports/:id', (req, res) => {
  const r = reports.find((x) => x.id === req.params.id);
  if (!r) return res.status(404).json({ detail: 'Reporte no encontrado' });
  res.json({ ...r, history: history.get(r.id) });
});

app.patch('/reports/:id/status', (req, res) => {
  const r = reports.find((x) => x.id === req.params.id);
  if (!r) return res.status(404).json({ detail: 'Reporte no encontrado' });
  const { to_status, note = '', operator_name = 'operador' } = req.body ?? {};
  if (!TRANSITIONS[r.status].includes(to_status))
    return res.status(409).json({ detail: `Transición no permitida: ${r.status} -> ${to_status}` });
  history.get(r.id).push({ from_status: r.status, to_status, note, operator_name, created_at: new Date().toISOString() });
  r.status = to_status;
  res.json({ ...r, history: history.get(r.id) });
});

app.post('/reports/:id/classify', (req, res) => {
  const r = reports.find((x) => x.id === req.params.id);
  if (!r) return res.status(404).json({ detail: 'Reporte no encontrado' });
  r.classification = makeClassification(r.category ?? 'otro', r.priority_level);
  r.classification_status = 'clasificado';
  res.json(r);
});

app.delete('/reports/:id', (req, res) => {
  const i = reports.findIndex((x) => x.id === req.params.id);
  if (i < 0) return res.status(404).json({ detail: 'Reporte no encontrado' });
  if (reports[i].source_type !== 'synthetic')
    return res.status(409).json({ detail: 'Solo se pueden eliminar reportes sintéticos' });
  reports.splice(i, 1); res.sendStatus(204);
});

app.get('/reports/:id/nearby', (req, res) => {
  const r = reports.find((x) => x.id === req.params.id);
  if (!r) return res.status(404).json({ detail: 'Reporte no encontrado' });
  const radius = Number(req.query.radius_m ?? 300);
  const d = (a, b) => { // distancia aproximada en metros (haversine)
    const R = 6371000, t = Math.PI / 180;
    const x = Math.sin(((b.latitude - a.latitude) * t) / 2) ** 2 +
      Math.cos(a.latitude * t) * Math.cos(b.latitude * t) * Math.sin(((b.longitude - a.longitude) * t) / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(x));
  };
  res.json(reports.filter((x) => x.id !== r.id && d(r, x) <= radius));
});

app.get('/dashboard/summary', (_q, res) => {
  const count = (k, v) => reports.filter((r) => r[k] === v).length;
  res.json({
    total: reports.length,
    by_status: Object.fromEntries(Object.keys(TRANSITIONS).map((s) => [s, count('status', s)])),
    by_priority: Object.fromEntries(PRIORITIES.map((p) => [p, count('priority_level', p)])),
    pending: count('status', 'nuevo') + count('status', 'en_revision'),
    attended: count('status', 'atendido'),
    synthetic_count: count('source_type', 'synthetic'),
    citizen_count: count('source_type', 'citizen_report'),
    generated_at: new Date().toISOString(),
  });
});

app.get('/neighborhoods', (_q, res) => {
  const sq = (name, dlat, dlon) => ({
    type: 'Feature', properties: { id: name, name, is_demo: true },
    geometry: { type: 'Polygon', coordinates: [[
      [CENTER.lon + dlon - 0.008, CENTER.lat + dlat - 0.006], [CENTER.lon + dlon + 0.008, CENTER.lat + dlat - 0.006],
      [CENTER.lon + dlon + 0.008, CENTER.lat + dlat + 0.006], [CENTER.lon + dlon - 0.008, CENTER.lat + dlat + 0.006],
      [CENTER.lon + dlon - 0.008, CENTER.lat + dlat - 0.006]]] },
  });
  res.json({ type: 'FeatureCollection', features: [sq('Sector Demo A', -0.01, -0.008), sq('Sector Demo B', 0.01, 0.008)] });
});

app.post('/notifications/subscribe', (req, res) =>
  req.body?.token ? res.sendStatus(204) : err422(res, 'token', 'Falta el token'));
app.post('/notifications/test', (_q, res) =>
  res.json({ mode: 'simulado', result: 'enviada', detail: 'Notificación simulada; no se envió un push real.' }));

app.listen(8000, () => console.log('Mock API en http://localhost:8000  (datos sintéticos)'));
