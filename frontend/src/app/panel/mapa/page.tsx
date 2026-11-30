'use client';
import { useState } from 'react';
import dynamic from 'next/dynamic';
import useSWR from 'swr';
import { api } from '@/lib/api';
import { PRIORITY_LABELS } from '@/lib/constants';
import type { PriorityLevel } from '@/lib/types';
import Filters, { EMPTY_FILTERS, qsOf } from '@/components/Filters';
import InterpretationNote from '@/components/InterpretationNote';
import { Empty, ErrorBox, Loading } from '@/components/AsyncState';

const ReportsMap = dynamic(() => import('@/components/ReportsMap'), { ssr: false, loading: () => <Loading height={360} label="Cargando mapa" /> });
const DOT: Record<PriorityLevel, string> = { baja: 'var(--p-baja)', media: 'var(--p-media)', alta: 'var(--p-alta)' };

export default function MapPage() {
  const [f, setF] = useState(EMPTY_FILTERS);
  const [zones, setZones] = useState(false);
  const qs = qsOf(f);
  const { data, error, mutate } = useSWR(`geojson${qs}`, () => api.reportsGeoJson(qs), { keepPreviousData: true });
  const z = useSWR(zones ? 'zones' : null, api.neighborhoods);

  return (
    <div className="map-page">
      <div className="page-head" style={{ marginBottom: 12 }}>
        <h1>Mapa de reportes</h1>
        <span className="meta num" role="status">{data ? `${data.features.length} reportes en el mapa` : ''}</span>
      </div>
      <Filters value={f} onChange={setF}>
        <label className="check"><input type="checkbox" checked={zones} onChange={(e) => setZones(e.target.checked)} />
          Mostrar zonas de referencia</label>
      </Filters>
      {z.error && zones && <p className="err" role="alert" style={{ marginTop: 0 }}>No se pudieron cargar las zonas de referencia.</p>}
      {error && !data ? <ErrorBox error={error} onRetry={() => mutate()} /> : !data ? <Loading height={360} label="Cargando reportes" /> : (
        <div className="mapbox">
          <ReportsMap data={data} zones={zones ? z.data : null} />
          {data.features.length === 0 && (
            <Empty text="No hay reportes con estos filtros." art="llantas" size={44} className="map-empty" />
          )}
        </div>
      )}
      <div className="map-legend" role="group" aria-label="Leyenda">
        {(Object.keys(PRIORITY_LABELS) as PriorityLevel[]).map((k) => (
          <span key={k}><span className="dot" style={{ background: DOT[k] }} aria-hidden="true" />Prioridad {PRIORITY_LABELS[k].toLowerCase()}</span>
        ))}
        <span><span className="dashed" aria-hidden="true" />Borde punteado: registro de demostración</span>
      </div>
      <InterpretationNote />
    </div>
  );
}
