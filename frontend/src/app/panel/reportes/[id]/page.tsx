'use client';
import { useEffect, useRef, useState } from 'react';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import useSWR from 'swr';
import { ArrowLeft, Bell, ImagePlus, RefreshCw } from 'lucide-react';
import { toast } from 'sonner';
import { api, errorMessage, photoSrc, validatePhoto } from '@/lib/api';
import Image from 'next/image';
import { CATEGORY_IMG, PRIORITY_LABELS, STATUS_LABELS, TXT, categoryLabel, fmtDate } from '@/lib/constants';
import { PriorityBadge, SourceBadge, StatusBadge } from '@/components/Badges';
import { ErrorBox, Loading } from '@/components/AsyncState';
import StatusChanger from '@/components/StatusChanger';

const LocationPicker = dynamic(() => import('@/components/LocationPicker'), { ssr: false, loading: () => <Loading height={200} label="Cargando mapa" /> });
const NO_RESPONSE_MS = 60000;

function PhotoPanel({ id, photoUrl, onDone }: { id: string; photoUrl: string | null; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [v, setV] = useState(0); // fuerza recarga de la imagen tras reemplazarla
  async function pick(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    e.target.value = '';
    if (!f) return;
    const m = validatePhoto(f);
    if (m) { setErr(m); return; }
    setErr(''); setBusy(true);
    try { await api.uploadPhoto(id, f); setV((x) => x + 1); onDone(); toast.success(photoUrl ? 'Foto reemplazada' : 'Foto agregada'); }
    catch (x) { setErr(errorMessage(x)); } finally { setBusy(false); }
  }
  const inputId = 'photo-up';
  return (
    <section className="panel" aria-label="Foto del reporte">
      <h2>Foto</h2>
      {photoUrl && (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img className="detail-photo" src={`${photoSrc(photoUrl)}${v ? `?v=${v}` : ''}`} alt="Foto aportada con el reporte" loading="lazy" />
          <p style={{ margin: '8px 0 0' }}><a href={photoSrc(photoUrl)} target="_blank" rel="noopener noreferrer" className="small">Ver en tamaño completo</a></p>
        </>
      )}
      <input id={inputId} className="photo-input" type="file" accept="image/jpeg,image/png,image/webp" capture="environment"
        onChange={pick} disabled={busy} aria-describedby={err ? 'photo-up-e' : undefined} />
      <label htmlFor={inputId} className="btn secondary" style={{ marginTop: photoUrl ? 12 : 0 }} aria-disabled={busy}>
        <ImagePlus size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />
        {busy ? 'Subiendo foto…' : photoUrl ? 'Reemplazar foto' : 'Agregar foto'}
      </label>
      {err && <p className="err" id="photo-up-e" role="alert">{err}</p>}
    </section>
  );
}

function Nearby({ id }: { id: string }) {
  const { data, error } = useSWR(`nb-${id}`, () => api.nearby(id));
  return (
    <section className="panel" aria-label="Reportes cercanos">
      <h2>Reportes cercanos (300 m)</h2>
      {error ? <p className="err" style={{ marginTop: 0 }}>No se pudieron cargar los reportes cercanos.</p>
        : !data ? <Loading height={40} />
        : data.length === 0 ? <p className="muted" style={{ margin: 0 }}>No hay reportes cercanos.</p> : (
          <ul className="list-links">
            {data.map((x) => (
              <li key={x.id}><Link href={`/panel/reportes/${x.id}`}>{x.description.length > 70 ? `${x.description.slice(0, 70)}…` : x.description}</Link> <SourceBadge source={x.source_type} /></li>
            ))}
          </ul>
        )}
    </section>
  );
}

/** Instante desde el que este cliente ve el estado pendiente; «sin respuesta» solo tras 60 s en ese estado. */
function usePendingTimer(pending: boolean) {
  const since = useRef<number | null>(null);
  const [stale, setStale] = useState(false);
  const [epoch, setEpoch] = useState(0);
  useEffect(() => {
    if (!pending) { since.current = null; setStale(false); return; }
    if (since.current == null) since.current = Date.now();
    const left = Math.max(0, NO_RESPONSE_MS - (Date.now() - since.current));
    const t = setTimeout(() => setStale(true), left);
    return () => clearTimeout(t);
  }, [pending, epoch]);
  const restart = () => { since.current = Date.now(); setStale(false); setEpoch((e) => e + 1); };
  return { stale, restart };
}

export default function Detail() {
  const { id } = useParams<{ id: string }>();
  const { data, error, mutate } = useSWR(`report-${id}`, () => api.getReport(id), {
    refreshInterval: (d) => (d?.classification_status === 'pendiente' ? 3000 : 0),
  });
  const zones = useSWR('neighborhoods', api.neighborhoods);
  const [busy, setBusy] = useState(false);
  const [notifBusy, setNotifBusy] = useState(false);
  const [retryErr, setRetryErr] = useState('');
  const pending = data?.classification_status === 'pendiente';
  const { stale, restart } = usePendingTimer(!!pending);

  if (error) return (
    <>
      <Link href="/panel/reportes" className="back"><ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />Volver a la lista</Link>
      <ErrorBox error={error} onRetry={() => mutate()} />
    </>
  );
  if (!data) return <><Loading height={32} label="Cargando reporte" /><div style={{ height: 16 }} /><Loading height={220} /></>;
  const r = data, c = r.classification;
  const zoneName = r.neighborhood_id
    ? zones.data?.features.find((f) => f.properties?.id === r.neighborhood_id)?.properties?.name as string | undefined
    : undefined;
  const zoneText = zones.error ? '—' : !zones.data ? 'Consultando…' : zoneName ?? 'Fuera de las zonas de referencia';
  const suggestedCat = c?.is_valid ? categoryLabel(c.category) : null;
  const differs = !!suggestedCat && c!.category !== r.category;

  async function retry() {
    setBusy(true); setRetryErr('');
    try { await api.classify(r.id); restart(); await mutate(); } catch (e) { setRetryErr(errorMessage(e)); } finally { setBusy(false); }
  }
  async function testNotif() {
    setNotifBusy(true);
    try {
      const n = await api.testNotification();
      if (n.mode === 'simulado') toast.info('Aviso simulado: Firebase no está configurado, no se envió un push real.');
      else if (n.result === 'enviada') toast.success('Aviso enviado');
      else toast.error(n.result === 'fallida' ? `No se pudo enviar el aviso. ${n.detail}` : `Resultado del aviso: ${n.result}. ${n.detail}`);
    } catch (e) { toast.error(errorMessage(e)); } finally { setNotifBusy(false); }
  }

  return (
    <>
      <Link href="/panel/reportes" className="back"><ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />Volver a la lista</Link>
      <div className="page-head"><h1>Detalle del reporte</h1></div>
      <div className="detail">
        <div>
          <section className="block">
            <div className="chips">
              {r.source_type === 'synthetic' && <SourceBadge source="synthetic" />}
              <StatusBadge status={r.status} />
              <PriorityBadge level={r.priority_level} score={r.priority_score} />
            </div>
            <p className="lead">{r.description}</p>
            <div className="cat-line">
              {r.category && CATEGORY_IMG[r.category] && (
                <Image src={CATEGORY_IMG[r.category]!.src} alt="" width={56} height={Math.round(56 * CATEGORY_IMG[r.category]!.h / CATEGORY_IMG[r.category]!.w)} sizes="56px" />
              )}
              <p className="muted">Categoría: {categoryLabel(r.category) ?? 'Sin categoría'} · Observado el {fmtDate(r.reported_at)}</p>
            </div>
          </section>

          <section className="block" aria-label="Clasificación de la IA">
            <h2>Clasificación</h2>
            <p className="muted small" style={{ marginBottom: 8 }}>{TXT.ai}</p>
            <div aria-live="polite">
              {pending && !stale && <p>Clasificando…</p>}
              {pending && stale && <p>La clasificación no respondió. Pendiente de revisión manual.</p>}
              {r.classification_status === 'fallida' && <p>No se pudo clasificar. Pendiente de revisión manual.</p>}
              {c && r.classification_status === 'clasificado' && (
                <>
                  {!c.is_valid && <p className="err" style={{ marginTop: 0 }}>Esta clasificación no es válida; no se considera confiable.</p>}
                  {differs && (
                    <p className="suggest">
                      <strong>La IA sugiere: {suggestedCat}</strong>
                      {r.category ? <> · La categoría del reporte sigue siendo {categoryLabel(r.category)}.</> : <> · El reporte no tiene categoría asignada.</>}
                    </p>
                  )}
                  <dl className="kv">
                    <dt>Categoría sugerida</dt><dd>{categoryLabel(c.category) ?? c.category}</dd>
                    <dt>Prioridad sugerida</dt><dd>{PRIORITY_LABELS[c.suggested_priority]}</dd>
                    <dt>Factores</dt><dd>{c.observed_factors.length ? c.observed_factors.join(', ') : '—'}</dd>
                    <dt>Justificación</dt><dd>{c.justification}</dd>
                  </dl>
                </>
              )}
            </div>
            {retryErr && <p className="err" role="alert">{retryErr}</p>}
            <button type="button" className="btn secondary" onClick={retry} disabled={busy || (pending && !stale)} style={{ marginTop: 12 }}>
              <RefreshCw size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />Reintentar clasificación
            </button>
          </section>

          <section className="block" aria-label="Historial de cambios">
            <h2>Historial</h2>
            {r.history.length === 0 ? <p className="muted">Sin cambios de estado registrados.</p> : (
              <ol className="timeline" style={{ listStyle: 'none', margin: 0 }}>
                {[...r.history].reverse().map((h, i) => (
                  <li key={i}>
                    <time dateTime={h.created_at}>{fmtDate(h.created_at)}</time>
                    {STATUS_LABELS[h.from_status]} → {STATUS_LABELS[h.to_status]} · {h.operator_name}
                    {h.note && <span className="muted"> — {h.note}</span>}
                  </li>
                ))}
              </ol>
            )}
          </section>
        </div>

        <div>
          <section className="panel" aria-label="Cambiar estado">
            <h2>Cambiar estado</h2>
            <StatusChanger report={r} onDone={(d) => mutate(d, { revalidate: false })} />
          </section>

          <section className="panel" aria-label="Ubicación">
            <h2>Ubicación</h2>
            <div className="minimap"><LocationPicker lat={r.latitude} lng={r.longitude} height={200} /></div>
            <dl className="kv">
              <dt>Coordenadas</dt><dd>{r.latitude.toFixed(5)}, {r.longitude.toFixed(5)}</dd>
              <dt>Zona</dt><dd>{zoneText}</dd>
              <dt>Observado</dt><dd>{fmtDate(r.reported_at)}</dd>
              <dt>Registrado</dt><dd>{fmtDate(r.created_at)}</dd>
            </dl>
          </section>

          <PhotoPanel id={r.id} photoUrl={r.photo_url} onDone={() => mutate()} />

          <Nearby id={r.id} />

          <section className="panel" aria-label="Notificaciones">
            <h2>Notificaciones</h2>
            <p className="muted small" style={{ marginBottom: 8 }}>Para recibir avisos en este navegador, usa el control «Avisos» de la barra lateral.</p>
            <button type="button" className="btn secondary" onClick={testNotif} disabled={notifBusy}>
              <Bell size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />{notifBusy ? 'Enviando…' : 'Enviar aviso de prueba'}
            </button>
          </section>
        </div>
      </div>
    </>
  );
}
