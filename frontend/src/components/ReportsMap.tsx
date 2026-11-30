'use client';
import { useEffect, useMemo } from 'react';
import Link from 'next/link';
import { MapContainer, TileLayer, CircleMarker, Popup, GeoJSON as GeoJSONLayer, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { MAP_CENTER, PRIORITY_COLORS, PRIORITY_LABELS, STATUS_LABELS, ZONE_COLOR, categoryLabel } from '@/lib/constants';
import type { PriorityLevel, ReportStatus } from '@/lib/types';
import { DemoChip } from './Badges';

function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap();
  useEffect(() => {
    if (points.length) map.fitBounds(L.latLngBounds(points), { padding: [30, 30], maxZoom: 16 });
  }, [points, map]);
  return null;
}

export default function ReportsMap({ data, zones }: { data: GeoJSON.FeatureCollection; zones?: GeoJSON.FeatureCollection | null }) {
  // GeoJSON trae [lon, lat]; Leaflet espera [lat, lon]
  const points = useMemo(() => data.features.map((f) => {
    const [lon, lat] = (f.geometry as GeoJSON.Point).coordinates;
    return [lat, lon] as [number, number];
  }), [data]);

  return (
    <MapContainer center={MAP_CENTER} zoom={12} style={{ height: '100%', width: '100%' }}>
      <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {zones && (
        <GeoJSONLayer key={`zonas-${zones.features.length}`} data={zones}
          style={{ color: ZONE_COLOR, weight: 1, dashArray: '6', fillOpacity: 0.05 }}
          onEachFeature={(f, l) => l.bindTooltip(`${f.properties?.name} · geometría de referencia`)} />
      )}
      <FitBounds points={points} />
      {data.features.map((f, i) => {
        const p = f.properties as Record<string, string>;
        const sim = p.source_type === 'synthetic';
        const level = p.priority_level as PriorityLevel;
        const desc = p.description.length > 120 ? `${p.description.slice(0, 120)}…` : p.description;
        return (
          <CircleMarker key={p.id} center={points[i]} radius={8}
            pathOptions={{ color: PRIORITY_COLORS[level], weight: sim ? 2.5 : 2, fillColor: PRIORITY_COLORS[level], fillOpacity: sim ? 0.25 : 0.7, dashArray: sim ? '4 3' : undefined }}>
            <Popup>
              {sim && <p><DemoChip /></p>}
              <p>{desc}</p>
              <span className="pop-meta">
                {STATUS_LABELS[p.status as ReportStatus] ?? p.status} · Prioridad {PRIORITY_LABELS[level]?.toLowerCase()}
                {p.category && ` · ${categoryLabel(p.category)}`}
              </span>
              <Link href={`/panel/reportes/${p.id}`}>Ver detalle</Link>
            </Popup>
          </CircleMarker>
        );
      })}
    </MapContainer>
  );
}
