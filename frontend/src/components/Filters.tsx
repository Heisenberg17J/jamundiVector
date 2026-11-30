'use client';
import { PRIORITY_LABELS, STATUS_LABELS } from '@/lib/constants';

export type F = { status: string; priority_level: string; source_type: string };
export const EMPTY_FILTERS: F = { status: '', priority_level: '', source_type: '' };

export function qsOf(f: F, extra: Record<string, string | number> = {}) {
  const p = new URLSearchParams();
  Object.entries({ ...f, ...extra }).forEach(([k, v]) => { if (v !== '' && v != null) p.set(k, String(v)); });
  const s = p.toString();
  return s ? `?${s}` : '';
}

export default function Filters({ value, onChange, children }: { value: F; onChange: (f: F) => void; children?: React.ReactNode }) {
  const set = (k: keyof F) => (e: React.ChangeEvent<HTMLSelectElement>) => onChange({ ...value, [k]: e.target.value });
  const dirty = Object.values(value).some(Boolean);
  return (
    <div className="filters" role="group" aria-label="Filtros">
      <div className="field"><label htmlFor="f-status">Estado</label>
        <select id="f-status" value={value.status} onChange={set('status')}>
          <option value="">Todos</option>
          {Object.entries(STATUS_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select></div>
      <div className="field"><label htmlFor="f-prio">Prioridad</label>
        <select id="f-prio" value={value.priority_level} onChange={set('priority_level')}>
          <option value="">Todas</option>
          {Object.entries(PRIORITY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select></div>
      <div className="field"><label htmlFor="f-src">Origen</label>
        <select id="f-src" value={value.source_type} onChange={set('source_type')}>
          <option value="">Todos</option>
          <option value="synthetic">Demostración</option>
          <option value="citizen_report">Ciudadano</option>
        </select></div>
      <button type="button" className="btn secondary clear" aria-disabled={!dirty} onClick={() => onChange(EMPTY_FILTERS)}>Limpiar filtros</button>
      {children}
    </div>
  );
}
