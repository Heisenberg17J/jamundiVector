import type {
  CreateReportInput, DashboardSummary, NotificationResult, Paginated, Report, ReportDetail, ReportStatus,
} from './types';

const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000/api/v1';

export class ApiError extends Error {
  constructor(public status: number, public detail: unknown) {
    super(typeof detail === 'string' ? detail : 'Datos inválidos');
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    // Con FormData no se fija Content-Type: el navegador añade el boundary multipart
    ...init, headers: init?.body instanceof FormData ? init.headers : { 'Content-Type': 'application/json', ...init?.headers }, cache: 'no-store',
  });
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, body?.detail ?? res.statusText);
  return body as T;
}

export const api = {
  createReport: (d: CreateReportInput) => request<Report>('/reports', { method: 'POST', body: JSON.stringify(d) }),
  listReports: (qs = '') => request<Paginated<Report>>(`/reports${qs}`),
  getReport: (id: string) => request<ReportDetail>(`/reports/${id}`),
  changeStatus: (id: string, to_status: ReportStatus, note?: string, operator_name?: string) =>
    request<ReportDetail>(`/reports/${id}/status`, { method: 'PATCH', body: JSON.stringify({ to_status, note, operator_name }) }),
  uploadPhoto: (id: string, file: File) => {
    const fd = new FormData(); fd.append('file', file);
    return request<Report>(`/reports/${id}/photo`, { method: 'POST', body: fd });
  },
  classify: (id: string) => request<Report>(`/reports/${id}/classify`, { method: 'POST' }),
  reportsGeoJson: (qs = '') => request<GeoJSON.FeatureCollection>(`/reports/geojson${qs}`),
  nearby: (id: string, r = 300) => request<Report[]>(`/reports/${id}/nearby?radius_m=${r}`),
  neighborhoods: () => request<GeoJSON.FeatureCollection>('/neighborhoods'),
  summary: () => request<DashboardSummary>('/dashboard/summary'),
  testNotification: () => request<NotificationResult>('/notifications/test', { method: 'POST' }),
};

export const photoSrc = (photoUrl: string) => `${BASE}${photoUrl}`;

export const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
export const PHOTO_MAX_BYTES = 5 * 1024 * 1024;
/** Valida tipo y tamaño en el cliente; devuelve el mensaje de error o null. */
export function validatePhoto(f: File): string | null {
  if (!PHOTO_TYPES.includes(f.type)) return 'La foto debe ser JPEG, PNG o WebP';
  if (f.size > PHOTO_MAX_BYTES) return 'La foto no puede superar 5 MB';
  return null;
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError && e.status >= 400 && e.status < 500 && typeof e.detail === 'string') return e.detail;
  return 'No se pudo conectar con el servidor';
}

export const subscribeNotifications = (token: string) =>
  request<void>('/notifications/subscribe', { method: 'POST', body: JSON.stringify({ token }) });
