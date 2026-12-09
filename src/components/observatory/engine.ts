// ============================================================
// کلاینت موتور تحلیلی مَحَل‌هاسکوپ (NeighborScope)
// سرویس پایتون در services/mahalat-engine اجرا می‌شود و از مسیر
// پراکسی Vite با پیشوند /mahat در دسترس است.
// ============================================================

export const ENGINE_ROOT = '/mahat';

export class EngineError extends Error {
  status: number;
  constructor(message: string, status = 0) {
    super(message);
    this.name = 'EngineError';
    this.status = status;
  }
}

export interface EngineHealth {
  ok: boolean;
  indicators: number;
}

export interface AnalysisRequest {
  name_fa: string;
  period: string;
  boundary_geojson: Record<string, unknown>;
  boundary_source?: string;
  boundary_confidence?: number | null;
  include_sentinel?: boolean;
  sources?: string[];
  uploads?: Record<string, string>;
  aliases?: string[];
  sensitivity?: boolean;
}

export interface EngineJob {
  job_id: string;
  stage: 'queued' | 'ingest' | 'compute' | 'publish' | 'done' | 'failed' | string;
  progress: number;
  sources?: Record<string, { ok: boolean; retrieved_at?: string; flags?: string[]; error?: string }>;
  analysis_id?: string;
  error?: string;
}

export interface UploadResult {
  upload_id: string;
  kind: string;
  input_hash: string;
  flags: string[];
}

export type JsonRecord = Record<string, unknown>;

export const UPLOAD_KINDS = [
  'survey',
  'listings',
  'complaints',
  'census',
  'population',
  'hazards',
  'gtfs',
  'admin_values',
  'field_points',
  'street_audit',
  'projects',
  'events',
] as const;

export type UploadKind = (typeof UPLOAD_KINDS)[number];

export const UPLOAD_KIND_FA: Record<UploadKind, string> = {
  survey: 'پیمایش میدانی (CSV)',
  listings: 'آگهی مسکن (CSV/JSON)',
  complaints: 'شکایت‌های ۱۳۷ (CSV)',
  census: 'سرشماری بلوکی (CSV)',
  population: 'جمعیت (CSV)',
  hazards: 'لایهٔ خطر (GeoJSON)',
  gtfs: 'GTFS (ZIP)',
  admin_values: 'مقدار اداری تأییدشده (CSV)',
  field_points: 'نقاط میدانی کالیبراسیون (CSV)',
  street_audit: 'ممیزی خیابان (JSON)',
  projects: 'پروژه‌های استخراج‌شده (JSON)',
  events: 'رویدادهای استخراج‌شده (JSON)',
};

export const LIVE_SOURCES = ['overpass', 'overpass_jobs', 'openmeteo', 'sentinel', 'landsat', 'ookla'] as const;

export const SOURCE_FA: Record<string, string> = {
  overpass: 'OpenStreetMap (ساختمان، شبکه، خدمات)',
  overpass_jobs: 'نقاط اشتغال OSM',
  openmeteo: 'کیفیت هوا (Open-Meteo/CAMS)',
  sentinel: 'پوشش سبز Sentinel-2',
  landsat: 'دمای سطح Landsat',
  ookla: 'سرعت اینترنت Ookla',
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${ENGINE_ROOT}${path}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        ...(init?.body && !(init.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new EngineError('موتور تحلیلی در دسترس نیست. سرویس local را اجرا کنید.');
  }
  const raw = await response.text();
  let payload: unknown = null;
  if (raw) {
    try {
      payload = JSON.parse(raw);
    } catch {
      if (!response.ok) throw new EngineError(raw.slice(0, 240), response.status);
      throw new EngineError('پاسخ موتور تحلیلی JSON معتبر نیست.', response.status);
    }
  }
  if (!response.ok) {
    const body = (payload ?? {}) as { detail?: unknown; message?: unknown };
    const detail = typeof body.detail === 'string'
      ? body.detail
      : Array.isArray(body.detail)
        ? body.detail.map((d) => (typeof d === 'object' && d ? String((d as { msg?: string }).msg ?? '') : String(d))).join('؛ ')
        : typeof body.message === 'string' ? body.message : `خطای موتور با کد ${response.status}`;
    throw new EngineError(detail, response.status);
  }
  return payload as T;
}

export const engine = {
  health: () => request<EngineHealth>('/health'),

  registry: () => request<JsonRecord[]>('/registry'),

  listAnalyses: () => request<Array<{ analysis_id: string; name_fa: string; period: string; status: string; created_at: string }>>('/analyses'),

  card: (analysisId: string, level = 4) =>
    request<JsonRecord>(`/analyses/${encodeURIComponent(analysisId)}/card?level=${level}`),

  section: (analysisId: string, key: string, level = 3) =>
    request<unknown>(`/analyses/${encodeURIComponent(analysisId)}/${key}?level=${level}`),

  evidence: (analysisId: string) =>
    request<JsonRecord>(`/analyses/${encodeURIComponent(analysisId)}/evidence?level=3`),

  createAnalysis: (body: AnalysisRequest) =>
    request<EngineJob>('/analyses', { method: 'POST', body: JSON.stringify(body) }),

  job: (jobId: string) => request<EngineJob>(`/jobs/${encodeURIComponent(jobId)}`),

  upload: (kind: UploadKind, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<UploadResult>(`/uploads/${kind}`, { method: 'POST', body: form });
  },

  decisions: (analysisId?: string) =>
    request<JsonRecord[]>(`/decisions${analysisId ? `?analysis_id=${encodeURIComponent(analysisId)}` : ''}`),

  logDecision: (body: {
    analysis_id: string;
    diagnosis_id?: string | null;
    decision: string;
    evidence_level?: number | null;
    alternatives?: string[];
    decided_by?: string;
    review_date?: string | null;
  }) => request<JsonRecord>('/decisions', { method: 'POST', body: JSON.stringify(body) }),

  citywide: (period: string) =>
    request<JsonRecord>('/citywide', { method: 'POST', body: JSON.stringify({ period }) }),

  cardHtmlUrl: (analysisId: string) => `${ENGINE_ROOT}/analyses/${encodeURIComponent(analysisId)}/card.html?level=4`,
  cardJsonUrl: (analysisId: string) => `${ENGINE_ROOT}/analyses/${encodeURIComponent(analysisId)}/card?level=4`,
  hexesUrl: (analysisId: string) => `${ENGINE_ROOT}/analyses/${encodeURIComponent(analysisId)}/hexes`,
};
