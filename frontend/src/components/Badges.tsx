import type { PriorityLevel, ReportStatus, SourceType } from '@/lib/types';
import { PRIORITY_LABELS, STATUS_LABELS } from '@/lib/constants';

const DOT: Record<PriorityLevel, string> = { baja: 'var(--p-baja)', media: 'var(--p-media)', alta: 'var(--p-alta)' };

export function StatusBadge({ status }: { status: ReportStatus }) {
  // key: al cambiar el estado el chip se remonta y hace un crossfade corto
  return <span key={status} className={`chip status s-${status}`}>{STATUS_LABELS[status]}</span>;
}

export function PriorityBadge({ level, score }: { level: PriorityLevel; score?: number }) {
  return (
    <span className="pri" title="Prioridad del reporte">
      <span className="dot" style={{ background: DOT[level] }} aria-hidden="true" />
      {PRIORITY_LABELS[level]}{score != null && <span className="muted num"> · {score}</span>}
    </span>
  );
}

export function DemoChip() {
  return <span className="chip demo" title="Registro de demostración">Demo</span>;
}

export function SourceBadge({ source }: { source: SourceType }) {
  return source === 'synthetic' ? <DemoChip /> : <span className="muted">Ciudadano</span>;
}
