'use client';
import { useEffect, useId, useRef, useState } from 'react';
import { Camera, ImagePlus, X } from 'lucide-react';
import { validatePhoto } from '@/lib/api';

export const PHOTO_HELP = 'Evita rostros, placas de vehículos y números de casa. La ubicación de la cámara se elimina al subirla.';

/** Selector de foto con vista previa. `onFile` recibe el archivo válido o null; la validación vive aquí. */
export default function PhotoField({ file, onFile, disabled, inputId }: {
  file: File | null; onFile: (f: File | null) => void; disabled?: boolean; inputId?: string;
}) {
  const auto = useId();
  const id = inputId ?? auto;
  const ref = useRef<HTMLInputElement>(null);
  const [err, setErr] = useState('');
  const [url, setUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!file) { setUrl(null); return; }
    const u = URL.createObjectURL(file);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);

  function pick(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    e.target.value = '';
    if (!f) return;
    const m = validatePhoto(f);
    setErr(m ?? '');
    if (!m) onFile(f);
  }
  function remove() { setErr(''); onFile(null); ref.current?.focus(); }

  return (
    <div className="field photo-field">
      <label htmlFor={id}>Foto (opcional)</label>
      <input ref={ref} id={id} className="photo-input" type="file" accept="image/jpeg,image/png,image/webp" capture="environment"
        onChange={pick} disabled={disabled} aria-describedby={`${id}-h${err ? ` ${id}-e` : ''}`} aria-invalid={!!err} />
      <label htmlFor={id} className="photo-drop" aria-hidden="true">
        {url
          // eslint-disable-next-line @next/next/no-img-element
          ? <img src={url} alt="" />
          : <span className="photo-empty"><Camera size={24} strokeWidth={1.75} aria-hidden="true" /><span><b>Tomar o elegir una foto</b><small>JPEG, PNG o WebP, hasta 5 MB</small></span></span>}
      </label>
      {url && <p className="sr-only" role="status">Foto seleccionada</p>}
      <div className="photo-actions">
        <label htmlFor={id} className="btn secondary">
          <ImagePlus size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />{file ? 'Cambiar foto' : 'Elegir foto'}
        </label>
        {file && <button type="button" className="btn ghost" onClick={remove} disabled={disabled}>
          <X size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />Quitar foto</button>}
      </div>
      <p className="help" id={`${id}-h`}>{PHOTO_HELP}</p>
      {err && <p className="err" id={`${id}-e`} role="alert">{err}</p>}
    </div>
  );
}
