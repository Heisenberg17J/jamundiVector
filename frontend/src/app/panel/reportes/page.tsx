'use client';
import { useState } from 'react';
import Link from 'next/link';
import useSWR from 'swr';
import { ChevronLeft, ChevronRight, Download, Image as ImageIcon } from 'lucide-react';
import { api } from '@/lib/api';
import type { Report } from '@/lib/types';
import { CATEGORY_LABELS, fmtDate } from '@/lib/constants';
import Filters, { EMPTY_FILTERS, qsOf, type F } from '@/components/Filters';
import { PriorityBadge, SourceBadge, StatusBadge } from '@/components/Badges';
import { Empty, ErrorBox, TableSkeleton } from '@/components/AsyncState';

const LIMIT = 20;

function exportCsv(items: Report[]) {
  const q = (s: unknown) => `"${String(s).replace(/"/g, '""')}"`;
  const head = ['id', 'descripcion', 'categoria', 'estado', 'prioridad', 'puntaje', 'origen', 'fecha'];
  const rows = items.map((r) => [r.id, r.description, r.category ?? '', r.status, r.priority_level, r.priority_score, r.source_type, r.reported_at].map(q).join(','));
  const blob = new Blob(['﻿' + [head.join(','), ...rows].join('\n')], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'reportes.csv'; a.click(); URL.revokeObjectURL(a.href);
}

export default function ListPage() {
  const [f, setF] = useState<F>(EMPTY_FILTERS);
  const [offset, setOffset] = useState(0);
  const qs = qsOf(f, { limit: LIMIT, offset });
  const { data, error, mutate } = useSWR(`list${qs}`, () => api.listReports(qs), { keepPreviousData: true });

  return (
    <>
      <div className="page-head"><h1>Reportes</h1></div>
      <Filters value={f} onChange={(x) => { setF(x); setOffset(0); }} />
      {error && !data ? <ErrorBox error={error} onRetry={() => mutate()} /> : !data ? <TableSkeleton /> : data.items.length === 0 ? (
        <Empty text="No hay reportes con estos filtros." />
      ) : (
        <div className="tblwrap">
          <table className="tbl stackable">
            <caption className="sr-only">Lista de reportes</caption>
            <thead><tr><th scope="col">Descripción</th><th scope="col">Categoría</th><th scope="col">Estado</th><th scope="col">Prioridad</th><th scope="col">Origen</th><th scope="col">Fecha</th></tr></thead>
            <tbody>
              {data.items.map((r, i) => (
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
          <nav className="pager" aria-label="Paginación">
            <button type="button" className="btn secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - LIMIT))}>
              <ChevronLeft size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />Anterior
            </button>
            <button type="button" className="btn secondary" disabled={offset + LIMIT >= data.total} onClick={() => setOffset(offset + LIMIT)}>
              Siguiente<ChevronRight size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />
            </button>
            <span className="grow" role="status">{offset + 1}–{Math.min(offset + LIMIT, data.total)} de {data.total}</span>
            <button type="button" className="btn secondary" onClick={() => exportCsv(data.items)}>
              <Download size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />Exportar CSV (esta página)
            </button>
          </nav>
        </div>
      )}
    </>
  );
}
