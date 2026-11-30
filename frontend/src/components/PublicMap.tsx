'use client';
import { useEffect, useMemo } from 'react';
import { MapContainer, TileLayer, CircleMarker, Popup, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { MAP_CENTER, PRIORITY_COLORS, STATUS_LABELS, categoryLabel, fmtDate } from '@/lib/constants';
import type { PriorityLevel, ReportStatus } from '@/lib/types';
import { DemoChip } from './Badges';

function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap();
  useEffect(() => {
    if (points.length) map.fitBounds(L.latLngBounds(points), { padding: [30, 30], maxZoom: 15 });
  }, [points, map]);
  return null;
}

export default function PublicMap({ data }: { data: GeoJSON.FeatureCollection }) {
  const points = useMemo(() => data.features.map((f) => {
    const [lon, lat] = (f.geometry as GeoJSON.Point).coordinates;
    return [lat, lon] as [number, number];
  }), [data]);

  return (
    <MapContainer center={MAP_CENTER} zoom={12} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
      <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <FitBounds points={points} />
      {data.features.map((f, i) => {
        const p = f.properties as Record<string, string>;
        const sim = p.source_type === 'synthetic';
        const level = p.priority_level as PriorityLevel;
        const cat = categoryLabel(p.category);
        const when = p.reported_at ?? p.created_at;
        return (
          <CircleMarker key={p.id} center={points[i]} radius={8}
            pathOptions={{ color: PRIORITY_COLORS[level], weight: sim ? 2.5 : 2, fillColor: PRIORITY_COLORS[level], fillOpacity: sim ? 0.25 : 0.7, dashArray: sim ? '4 3' : undefined }}>
            <Popup>
              {sim && <p><DemoChip /></p>}
              <p>{cat ?? 'Sin categoría'}</p>
              <span className="pop-meta">
                {STATUS_LABELS[p.status as ReportStatus] ?? p.status}{when && ` · ${fmtDate(when)}`}
              </span>
            </Popup>
          </CircleMarker>
        );
      })}
    </MapContainer>
  );
}
