import type { Category, PriorityLevel, ReportStatus } from './types';

export const TRANSITIONS: Record<ReportStatus, ReportStatus[]> = {
  nuevo: ['en_revision', 'descartado'],
  en_revision: ['asignado', 'descartado'],
  asignado: ['atendido', 'en_revision'],
  atendido: [],
  descartado: [],
};
export const STATUS_LABELS: Record<ReportStatus, string> = {
  nuevo: 'Nuevo', en_revision: 'En revisión', asignado: 'Asignado', atendido: 'Atendido', descartado: 'Descartado',
};
// Tonos para la barra de distribución por estado (acento y neutros; el color nunca es el único canal: hay leyenda en texto)
export const STATUS_COLORS: Record<ReportStatus, string> = {
  nuevo: 'oklch(0.44 0.16 262)',
  en_revision: 'oklch(0.60 0.12 262)',
  asignado: 'oklch(0.78 0.07 262)',
  atendido: 'oklch(0.45 0.02 250)',
  descartado: 'oklch(0.82 0.01 250)',
};
export const PRIORITY_LABELS: Record<PriorityLevel, string> = { baja: 'Baja', media: 'Media', alta: 'Alta' };
// Valores literales (Leaflet los escribe como atributos SVG, donde var() no aplica). Espejo de --p-* en globals.css.
export const PRIORITY_COLORS: Record<PriorityLevel, string> = {
  baja: 'oklch(0.55 0.10 155)', media: 'oklch(0.66 0.17 50)', alta: 'oklch(0.55 0.19 27)',
};
export const CATEGORY_LABELS: Record<Category, string> = {
  recipiente_con_agua: 'Recipiente con agua', llantas: 'Llantas', residuos: 'Residuos',
  canal_o_charco: 'Canal o charco', otro: 'Otro',
};
// Ilustraciones recortadas de la infografía «¿Dónde se crían los mosquitos?» (public/img)
export const CATEGORY_IMG: Partial<Record<Category, { src: string; w: number; h: number; alt: string }>> = {
  recipiente_con_agua: { src: '/img/criadero-recipiente_con_agua.webp', w: 600, h: 560, alt: 'Ilustración de un balde, una taza y una regadera con agua y larvas de mosquito sobre una mesa' },
  llantas: { src: '/img/criadero-llantas.webp', w: 600, h: 575, alt: 'Ilustración de llantas apiladas con agua estancada y larvas de mosquito en su interior' },
  canal_o_charco: { src: '/img/criadero-canaleta.webp', w: 606, h: 560, alt: 'Ilustración de una canaleta de techo obstruida con hojas y agua con larvas de mosquito' },
  residuos: { src: '/img/criadero-canal_o_charco.webp', w: 606, h: 575, alt: 'Ilustración de un charco en un camino y una botella con agua y larvas de mosquito en un jardín' },
};
export const ZONE_COLOR = 'oklch(0.44 0.16 262)';
export const categoryLabel = (c: string | null | undefined) =>
  c ? (CATEGORY_LABELS as Record<string, string>)[c] ?? c : null;

export const TXT = {
  mapNote: 'Este mapa muestra la concentración de reportes registrados, incluidos los registros de demostración. No representa casos de dengue, zika o chikungunya ni riesgo de contagio.',
  footer: 'Prototipo académico de apoyo a la gestión ambiental. No diagnostica ni reemplaza a las autoridades de salud. Toda decisión requiere revisión humana.',
  ai: 'Sugerencia de la IA, pendiente de revisión humana',
  brandNote: 'Proyecto académico. Colores inspirados en la bandera de Jamundí; no es un canal oficial de la Alcaldía.',
  confirm: 'Tu reporte será revisado por una persona. Este sistema no diagnostica enfermedades.',
};
export const MAP_CENTER: [number, number] = [
  Number(process.env.NEXT_PUBLIC_MAP_CENTER_LAT ?? 3.26),
  Number(process.env.NEXT_PUBLIC_MAP_CENTER_LON ?? -76.54),
];
export const fmtDate = (s: string) => new Date(s).toLocaleString('es-CO', { dateStyle: 'medium', timeStyle: 'short' });
