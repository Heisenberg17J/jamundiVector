'use client';
import Image from 'next/image';
import { errorMessage } from '@/lib/api';
import { CATEGORY_IMG } from '@/lib/constants';
import type { Category } from '@/lib/types';

export function Loading({ height = 120, label = 'Cargando' }: { height?: number; label?: string }) {
  return <div className="skel" role="status" aria-label={label} style={{ height }} />;
}
export function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Cargando reportes" style={{ display: 'grid', gap: 8 }}>
      {Array.from({ length: rows }, (_, i) => <div key={i} className="skel" style={{ height: 40 }} />)}
    </div>
  );
}
export function Empty({ text, art = 'recipiente_con_agua', size = 72, className = '' }: { text: string; art?: Category; size?: number; className?: string }) {
  const img = CATEGORY_IMG[art];
  return (
    <div className={`state empty ${className}`.trim()} role="status">
      {img && <Image src={img.src} alt="" width={size} height={Math.round(size * img.h / img.w)} className="state-art" sizes={`${size}px`} />}
      <p style={{ margin: 0 }}>{text}</p>
    </div>
  );
}
export function ErrorBox({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  return (
    <div className="state" role="alert">
      <p className="err" style={{ marginTop: 0 }}>{errorMessage(error)}</p>
      <button type="button" className="btn secondary" onClick={onRetry}>Reintentar</button>
    </div>
  );
}
