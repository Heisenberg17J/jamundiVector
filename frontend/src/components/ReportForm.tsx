'use client';
import { useEffect, useState } from 'react';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import Image from 'next/image';
import { useSearchParams } from 'next/navigation';
import { Check, CircleHelp, LocateFixed, MoreHorizontal } from 'lucide-react';
import { toast } from 'sonner';
import { api, ApiError, errorMessage, photoSrc } from '@/lib/api';
import PhotoField from './PhotoField';
import { CATEGORY_IMG, CATEGORY_LABELS, MAP_CENTER, TXT } from '@/lib/constants';
import type { Category, Report } from '@/lib/types';

const LocationPicker = dynamic(() => import('./LocationPicker'), {
  ssr: false, loading: () => <div className="skel" role="status" aria-label="Cargando mapa" style={{ height: 320 }} />,
});

const nowLocal = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
const CAT_OPTIONS: { value: Category | ''; label: string; hint: string }[] = [
  { value: 'recipiente_con_agua', label: CATEGORY_LABELS.recipiente_con_agua, hint: 'Baldes, tanques y materas' },
  { value: 'llantas', label: CATEGORY_LABELS.llantas, hint: 'Llantas que acumulan agua' },
  { value: 'canal_o_charco', label: CATEGORY_LABELS.canal_o_charco, hint: 'Canaletas y desagües' },
  { value: 'residuos', label: CATEGORY_LABELS.residuos, hint: 'Basura, botellas y charcos' },
  { value: 'otro', label: 'Otro', hint: 'Otro lugar con agua estancada' },
  { value: '', label: 'No estoy seguro', hint: 'Una persona lo clasificará' },
];
const FIELD_IDS: Record<string, string> = { description: 'desc', category: 'cat', reported_at: 'when', latitude: 'lat', longitude: 'lng' };

export default function ReportForm({ context = 'citizen' }: { context?: 'panel' | 'citizen' }) {
  const panel = context === 'panel';
  const [description, setDescription] = useState('');
  const preset = useSearchParams().get('categoria');
  const [category, setCategory] = useState<Category | ''>(preset && preset in CATEGORY_LABELS ? (preset as Category) : '');
  // La fecha depende del reloj del cliente: se inicializa en un efecto para no desajustar la hidratación
  const [when, setWhen] = useState('');
  const [maxWhen, setMaxWhen] = useState('');
  const [lat, setLat] = useState(String(MAP_CENTER[0]));
  const [lng, setLng] = useState(String(MAP_CENTER[1]));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [general, setGeneral] = useState('');
  const [geoMsg, setGeoMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<Report | null>(null);
  const [photo, setPhoto] = useState<File | null>(null);
  const [photoFailed, setPhotoFailed] = useState(false);
  const [uploading, setUploading] = useState(false);

  useEffect(() => { const n = nowLocal(); setWhen(n); setMaxWhen(n); }, []);

  function reset() {
    setDescription(''); setCategory(''); setWhen(nowLocal()); setMaxWhen(nowLocal());
    setErrors({}); setGeneral(''); setGeoMsg(''); setDone(null);
    setPhoto(null); setPhotoFailed(false);
  }

  function geolocate() {
    setGeoMsg('');
    if (!navigator.geolocation) { setGeoMsg('Tu navegador no permite obtener la ubicación. Marca el punto en el mapa.'); return; }
    setGeoMsg('Buscando tu ubicación…');
    navigator.geolocation.getCurrentPosition(
      (p) => { setLat(p.coords.latitude.toFixed(6)); setLng(p.coords.longitude.toFixed(6)); setGeoMsg('Ubicación actualizada.'); },
      () => setGeoMsg('No se pudo obtener tu ubicación. Marca el punto en el mapa.'),
    );
  }

  function focusFirst(errs: Record<string, string>) {
    const first = Object.keys(FIELD_IDS).find((k) => errs[k]);
    if (first) setTimeout(() => document.getElementById(FIELD_IDS[first])?.focus(), 0);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const la = Number(lat), lo = Number(lng), errs: Record<string, string> = {};
    const d = description.trim();
    if (d.length < 10 || d.length > 1000) errs.description = 'La descripción debe tener entre 10 y 1000 caracteres';
    if (lat === '' || !Number.isFinite(la) || la < -90 || la > 90) errs.latitude = 'Latitud fuera de rango (-90 a 90)';
    if (lng === '' || !Number.isFinite(lo) || lo < -180 || lo > 180) errs.longitude = 'Longitud fuera de rango (-180 a 180)';
    if (!when || new Date(when).getTime() > Date.now()) errs.reported_at = 'La fecha no puede ser futura';
    setErrors(errs); setGeneral('');
    if (Object.keys(errs).length) { focusFirst(errs); return; }
    setBusy(true);
    try {
      const r = await api.createReport({
        description: d, category: category || null, reported_at: new Date(when).toISOString(), latitude: la, longitude: lo,
      });
      let created = r, failed = false;
      if (photo) {
        setUploading(true);
        try { created = await api.uploadPhoto(r.id, photo); } catch { failed = true; } finally { setUploading(false); }
      }
      setPhotoFailed(failed); setDone(created);
      if (failed) toast.warning('El reporte se registró, pero la foto no se pudo subir.'); else toast.success('Reporte enviado');
      window.scrollTo({ top: 0 });
    } catch (err) {
      if (err instanceof ApiError && err.status === 422 && Array.isArray(err.detail)) {
        const m: Record<string, string> = {};
        let extra = '';
        for (const x of err.detail as { loc: string[]; msg: string }[]) {
          const key = String(x.loc?.[1]);
          if (key in FIELD_IDS) m[key] = x.msg; else extra = x.msg;
        }
        setErrors(m); setGeneral(extra); focusFirst(m);
      } else setGeneral(errorMessage(err));
    } finally { setBusy(false); }
  }

  if (done) return (
    <div className="done" role="status">
      <h1>Reporte registrado</h1>
      <p>{TXT.confirm}</p>
      {photoFailed && <p className="err" role="alert">El reporte se registró, pero la foto no se pudo subir.{panel ? ' Puedes reintentar desde el detalle del reporte.' : ''}</p>}
      {done.photo_url && (
        // eslint-disable-next-line @next/next/no-img-element
        <img className="done-photo" src={photoSrc(done.photo_url)} alt="Foto aportada con el reporte" />
      )}
      <p className="muted">Identificador del reporte: <code>{done.id}</code></p>
      <div className="row" style={{ marginTop: 20 }}>
        <button type="button" className="btn" onClick={reset}>Registrar otro reporte</button>
        {panel && <Link href={`/panel/reportes/${done.id}`} className="btn secondary">Ver el reporte</Link>}
        {!panel && <Link href="/" className="btn secondary">Volver al inicio</Link>}
      </div>
    </div>
  );

  const picked = (a: number, b: number) => { setLat(a.toFixed(6)); setLng(b.toFixed(6)); };
  const fieldErr = (k: string) => errors[k] ? <p className="err" id={`e-${k}`}>{errors[k]}</p> : null;
  const desc = (k: string, extra?: string) => [errors[k] ? `e-${k}` : '', extra ?? ''].filter(Boolean).join(' ') || undefined;

  return (
    <form onSubmit={submit} className={panel ? 'form split' : 'form'} noValidate>
      <h1>{panel ? 'Nuevo reporte' : 'Reportar un posible criadero'}</h1>
      <p className="intro">Cuéntanos qué viste y dónde. Los campos marcados con asterisco son obligatorios.</p>

      <div className="form-grid">
      <div className="form-col">
      <div className="field">
        <label htmlFor="desc">Descripción *</label>
        <textarea id="desc" value={description} maxLength={1000} required onChange={(e) => setDescription(e.target.value)}
          aria-describedby={desc('description', 'desc-h')} aria-invalid={!!errors.description} />
        <p className="help" id="desc-h">Describe lo que observas. No escribas nombres, teléfonos ni direcciones exactas. <span className="num">{description.length}/1000</span></p>
        {fieldErr('description')}
      </div>

      <fieldset className="field">
        <legend id="cat-legend">Tipo de lugar (opcional)</legend>
        <div className="cats" role="radiogroup" aria-labelledby="cat-legend" aria-describedby={desc('category')}>
          {CAT_OPTIONS.map((o, i) => {
            const img = o.value ? CATEGORY_IMG[o.value] : undefined;
            return (
              <label key={o.value || 'ninguna'} className="cat">
                <input type="radio" name="category" id={i === 0 ? 'cat' : undefined} value={o.value} checked={category === o.value}
                  onChange={() => setCategory(o.value)} />
                <span className="card">
                  {img
                    ? <Image src={img.src} alt="" width={img.w} height={img.h} sizes="(max-width: 640px) 45vw, 200px" />
                    : <span className="noart">{o.value === 'otro' ? <MoreHorizontal size={28} strokeWidth={1.75} aria-hidden="true" /> : <CircleHelp size={28} strokeWidth={1.75} aria-hidden="true" />}</span>}
                  <span className="cap">
                    <b>{o.label}<Check size={16} strokeWidth={2.25} className="tick" aria-hidden="true" /></b>
                    <small>{o.hint}</small>
                  </span>
                </span>
              </label>
            );
          })}
        </div>
        {fieldErr('category')}
      </fieldset>

      <div className="field">
        <label htmlFor="when">Fecha y hora de la observación *</label>
        <input id="when" type="datetime-local" value={when} max={maxWhen || undefined} required
          onChange={(e) => setWhen(e.target.value)} aria-describedby={desc('reported_at')} aria-invalid={!!errors.reported_at} />
        {fieldErr('reported_at')}
      </div>

      <PhotoField file={photo} onFile={setPhoto} disabled={busy} />

      </div>
      <div className="form-col">
      <fieldset className="field">
        <legend>Ubicación *</legend>
        <p className="help" style={{ marginTop: 0, marginBottom: 8 }}>Haz clic en el mapa para marcar el punto, o escribe las coordenadas.</p>
        <div className="picker"><LocationPicker lat={Number(lat)} lng={Number(lng)} onChange={picked} /></div>
        <div className="coords">
          <div>
            <label htmlFor="lat">Latitud</label>
            <input id="lat" type="number" inputMode="decimal" step="any" value={lat} onChange={(e) => setLat(e.target.value)}
              className="num" aria-describedby={desc('latitude')} aria-invalid={!!errors.latitude} />
          </div>
          <div>
            <label htmlFor="lng">Longitud</label>
            <input id="lng" type="number" inputMode="decimal" step="any" value={lng} onChange={(e) => setLng(e.target.value)}
              className="num" aria-describedby={desc('longitude')} aria-invalid={!!errors.longitude} />
          </div>
        </div>
        {fieldErr('latitude')}{fieldErr('longitude')}
        <button type="button" className="btn secondary" onClick={geolocate} style={{ marginTop: 8 }}>
          <LocateFixed size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />Usar mi ubicación
        </button>
        <p className="help" role="status">{geoMsg}</p>
      </fieldset>
      </div>
      </div>

      <div aria-live="polite">{general && <p className="err" role="alert">{general}</p>}</div>
      <button type="submit" className="btn lg" disabled={busy}>{uploading ? 'Subiendo foto…' : busy ? 'Enviando…' : 'Enviar reporte'}</button>
      <p className="sr-only" role="status">{uploading ? 'Subiendo foto' : busy ? 'Enviando el reporte' : ''}</p>
    </form>
  );
}
