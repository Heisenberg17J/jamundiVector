export type ReportStatus = 'nuevo' | 'en_revision' | 'asignado' | 'atendido' | 'descartado';
export type PriorityLevel = 'baja' | 'media' | 'alta';
export type SourceType = 'synthetic' | 'citizen_report';
export type Category = 'recipiente_con_agua' | 'llantas' | 'residuos' | 'canal_o_charco' | 'otro';
export type ClassificationStatus = 'pendiente' | 'clasificado' | 'fallida';

export interface Classification {
  category: string; observed_factors: string[]; suggested_priority: PriorityLevel;
  justification: string; is_valid: boolean;
}
export interface Report {
  id: string; description: string; category: Category | null; status: ReportStatus;
  classification_status: ClassificationStatus; priority_score: number; priority_level: PriorityLevel;
  source_type: SourceType; reported_at: string; created_at: string; latitude: number; longitude: number;
  neighborhood_id: string | null; classification: Classification | null; photo_url: string | null;
}
export interface StatusChange {
  from_status: ReportStatus; to_status: ReportStatus; note: string; operator_name: string; created_at: string;
}
export interface ReportDetail extends Report { history: StatusChange[] }
export interface Paginated<T> { items: T[]; total: number; limit: number; offset: number }
export interface DashboardSummary {
  total: number; by_status: Record<ReportStatus, number>; by_priority: Record<PriorityLevel, number>;
  pending: number; attended: number; synthetic_count: number; citizen_count: number; generated_at: string;
}
export interface CreateReportInput {
  description: string; category?: Category | null; reported_at?: string; latitude: number; longitude: number;
}
export interface NotificationResult { mode: 'real' | 'simulado'; result: string; detail: string }
