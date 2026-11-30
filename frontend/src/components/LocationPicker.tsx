'use client';
import { useEffect } from 'react';
import { MapContainer, TileLayer, CircleMarker, useMap, useMapEvents } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { MAP_CENTER } from '@/lib/constants';

function Clicks({ onPick }: { onPick: (lat: number, lng: number) => void }) {
  useMapEvents({ click: (e) => onPick(e.latlng.lat, e.latlng.lng) });
  return null;
}
function Recenter({ lat, lng }: { lat: number; lng: number }) {
  const map = useMap();
  useEffect(() => { map.setView([lat, lng], map.getZoom()); }, [lat, lng, map]);
  return null;
}

export default function LocationPicker({ lat, lng, onChange, height = 320 }: {
  lat: number; lng: number; onChange?: (lat: number, lng: number) => void; height?: number;
}) {
  const ok = Number.isFinite(lat) && Number.isFinite(lng) && Math.abs(lat) <= 90 && Math.abs(lng) <= 180;
  return (
    <MapContainer center={ok ? [lat, lng] : MAP_CENTER} zoom={14} style={{ height, width: '100%' }}
      scrollWheelZoom={!!onChange}>
      <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {onChange && <Clicks onPick={onChange} />}
      {ok && (
        <>
          <CircleMarker center={[lat, lng]} radius={9} pathOptions={{ color: '#a8231c', weight: 3, fillOpacity: 0.35 }} />
          <Recenter lat={lat} lng={lng} />
        </>
      )}
    </MapContainer>
  );
}
