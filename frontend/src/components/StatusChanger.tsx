'use client';
import { useState } from 'react';
import { toast } from 'sonner';
import { api, errorMessage } from '@/lib/api';
import { STATUS_LABELS, TRANSITIONS } from '@/lib/constants';
import type { ReportDetail, ReportStatus } from '@/lib/types';

export default function StatusChanger({ report, onDone }: { report: ReportDetail; onDone: (r: ReportDetail) => void }) {
  const options = TRANSITIONS[report.status];
  const [to, setTo] = useState<ReportStatus | ''>('');
  const [note, setNote] = useState('');
  const [op, setOp] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  if (!options.length) return <p className="muted" style={{ margin: 0 }}>Estado final: no admite más cambios.</p>;

  async function go(e: React.FormEvent) {
    e.preventDefault();
    if (!to) { setErr('Elige el nuevo estado'); return; }
    setBusy(true); setErr('');
    try {
      const updated = await api.changeStatus(report.id, to, note.trim() || undefined, op.trim() || undefined);
      onDone(updated);
      toast.success(`Estado actualizado: ${STATUS_LABELS[to]}`);
      setTo(''); setNote('');
    } catch (x) { setErr(errorMessage(x)); } finally { setBusy(false); }
  }

  return (
    <form onSubmit={go} noValidate>
      <fieldset className="field">
        <legend>Nuevo estado</legend>
        <div className="seg">
          {options.map((s) => (
            <label key={s}>
              <input type="radio" name="to_status" value={s} checked={to === s}
                onChange={() => { setTo(s); setErr(''); }} />
              <span>{STATUS_LABELS[s]}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="field">
        <label htmlFor="note">Nota (opcional)</label>
        <input id="note" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="op">Nombre del operador</label>
        <input id="op" value={op} maxLength={80} placeholder="operador" autoComplete="name" onChange={(e) => setOp(e.target.value)} />
      </div>
      <div aria-live="polite">{err && <p className="err" role="alert" style={{ marginTop: 0 }}>{err}</p>}</div>
      <button type="submit" className="btn" disabled={busy}>{busy ? 'Guardando…' : 'Confirmar cambio'}</button>
    </form>
  );
}
