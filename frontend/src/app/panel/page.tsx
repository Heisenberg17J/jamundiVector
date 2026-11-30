'use client';
import Link from 'next/link';
import useSWR from 'swr';
import { Image as ImageIcon, RefreshCw } from 'lucide-react';
import { api } from '@/lib/api';
import { CATEGORY_LABELS, PRIORITY_COLORS, PRIORITY_LABELS, STATUS_COLORS, STATUS_LABELS, fmtDate } from '@/lib/constants';
import type { Report } from '@/lib/types';
import { Empty, ErrorBox, Loading, TableSkeleton } from '@/components/AsyncState';
import { PriorityBadge, SourceBadge, StatusBadge } from '@/components/Badges';

const QUEUE_SIZE = 10;

function Distribution({ title, data, labels, colors }: {
  title: string; data: Record<string, number>; labels: Record<string, string>; colors: Record<string, string>;
}) {
  const entries = Object.keys(labels).map((k) => [k, data[k] ?? 0] as const);
  const total = entries.reduce((a, [, v]) => a + v, 0);
  const summary = entries.map(([k, v]) => `${labels[k]}: ${v}`).join(', ');
  return (
    <section aria-label={title}>
      <h2>{title}</h2>
      <div className="stack" role="img" aria-label={`${title}. ${summary}`}>
        {entries.filter(([, v]) => v > 0).map(([k, v]) => (
          <span key={k} style={{ flex: v, background: colors[k] }} title={`${labels[k]}: ${v}`} />
        ))}
      </div>
      {total === 0 && <p className="muted small" style={{ marginTop: 8 }}>Sin datos todavía.</p>}
      <ul className="legend-list">
        {entries.map(([k, v]) => (
          <li key={k}><span className="dot" style={{ background: colors[k] }} aria-hidden="true" />{labels[k]} <strong className="num">{v}</strong></li>
        ))}
      </ul>
    </section>
  );
}

async function loadQueue(): Promise<Report[]> {
  const [a, b] = await Promise.all([
    api.listReports('?status=nuevo&limit=200'),
    api.listReports('?status=en_revision&limit=200'),
  ]);
  return [...a.items, ...b.items].sort((x, y) => y.priority_score - x.priority_score);
}

export default function Dashboard() {
  const s = useSWR('summary', api.summary);
  const q = useSWR('queue', loadQueue);
  const refresh = () => { s.mutate(); q.mutate(); };
  const d = s.data;

  return (
    <>
      <div className="page-head">
        <h1>Resumen</h1>
        <div className="row" style={{ alignItems: 'center' }}>
          {d && <span className="meta">Actualizado {fmtDate(d.generated_at)}</span>}
          <button type="button" className="btn secondary" onClick={refresh}>
            <RefreshCw size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />Actualizar
          </button>
        </div>
      </div>

      {s.error ? <ErrorBox error={s.error} onRetry={() => s.mutate()} /> : !d ? <Loading height={92} label="Cargando cifras" /> : (
        <>
          <div className="kpis" role="group" aria-label="Cifras principales">
            {([
              ['Total de reportes', d.total], ['Pendientes', d.pending], ['Atendidos', d.attended], ['Prioridad alta', d.by_priority.alta],
            ] as const).map(([l, v], i) => (
              <div className="kpi enter" key={l} style={{ '--i': i } as React.CSSProperties}>
                <div className="v">{v}</div><div className="l">{l}</div>
              </div>
            ))}
          </div>
          <div className="dist enter" style={{ '--i': 4 } as React.CSSProperties}>
            <Distribution title="Por estado" data={d.by_status} labels={STATUS_LABELS} colors={STATUS_COLORS} />
            <Distribution title="Por prioridad" data={d.by_priority} labels={PRIORITY_LABELS} colors={PRIORITY_COLORS} />
          </div>
        </>
      )}

      <div className="section-title">
        <h2>Cola de atención</h2>
        <Link href="/panel/reportes" className="small">Ver todos los reportes</Link>
      </div>
      {q.error ? <ErrorBox error={q.error} onRetry={() => q.mutate()} /> : !q.data ? <TableSkeleton rows={5} /> : q.data.length === 0 ? (
        <Empty text="No hay reportes nuevos ni en revisión." />
      ) : (
        <div className="tblwrap">
          <table className="tbl stackable">
            <caption className="sr-only">Reportes nuevos y en revisión, ordenados por prioridad</caption>
            <thead><tr><th scope="col">Descripción</th><th scope="col">Categoría</th><th scope="col">Estado</th><th scope="col">Prioridad</th><th scope="col">Origen</th><th scope="col">Fecha</th></tr></thead>
            <tbody>
              {q.data.slice(0, QUEUE_SIZE).map((r, i) => (
                <tr key={r.id} className="enter" style={{ '--i': Math.min(i, 7) } as React.CSSProperties}>
                  <td className="desc"><Link href={`/panel/reportes/${r.id}`}>{r.description}</Link>{r.photo_url && <ImageIcon size={14} strokeWidth={1.75} className="photo-flag" aria-label="Tiene foto" role="img" />}</td>
                  <td data-label="Categoría">{r.category ? CATEGORY_LABELS[r.category] : '—'}</td>
                  <td data-label="Estado"><StatusBadge status={r.status} /></td>
                  <td data-label="Prioridad"><PriorityBadge level={r.priority_level} score={r.priority_score} /></td>
                  <td data-label="Origen"><SourceBadge source={r.source_type} /></td>
                  <td data-label="Fecha">{fmtDate(r.reported_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {d && q.data && q.data.length > QUEUE_SIZE && <p className="demo-note">Se muestran {QUEUE_SIZE} de {q.data.length} reportes en cola.</p>}
      {d && d.synthetic_count > 0 && <p className="demo-note">Incluye {d.synthetic_count} registros de demostración.</p>}
    </>
  );
}
