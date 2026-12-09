import { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, Loader2, RefreshCw, Upload } from 'lucide-react';
import '../styles/observatory.css';
import ObservatoryMap, { type SelectedNeighborhood } from './observatory/ObservatoryMap';
import {
  engine,
  EngineError,
  LIVE_SOURCES,
  SOURCE_FA,
  UPLOAD_KINDS,
  UPLOAD_KIND_FA,
  type EngineHealth,
  type EngineJob,
  type UploadKind,
  type UploadResult,
} from './observatory/engine';

/* ------------------------------------------------------------------ ابزارها */
const FA = '۰۱۲۳۴۵۶۷۸۹';
const fa = (x: number | null | undefined, d = 0): string => {
  if (x == null || !Number.isFinite(x)) return '—';
  return x.toFixed(d).replace(/\d/g, (c) => FA[+c]).replace('.', '٫').replace('-', '−');
};
const faDate = (iso: string | null | undefined): string => {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat('fa-IR', { dateStyle: 'short', timeStyle: 'short' }).format(d);
};

const RING: Record<string, string> = { C: 'ظرفیت', A: 'دسترسی', U: 'استفاده', E: 'تجربه', O: 'پیامد' };
const RING_KEYS = ['C', 'A', 'U', 'E', 'O'];
const CAPITAL_FA: Record<string, string> = {
  H: 'انسانی',
  S: 'اجتماعی',
  E: 'اقتصادی',
  P: 'کالبدی',
  N: 'طبیعی',
  C: 'فرهنگی',
  G: 'نهادی/حکمرانی',
  R: 'شبکهای',
};
const BAND: Array<[number, string, string]> = [
  [39, 'بحرانی', '#b03a3e'],
  [59, 'ضعیف', '#d9822b'],
  [74, 'متوسط', '#e9c46a'],
  [89, 'خوب', '#7fb069'],
  [101, 'عالی', '#0e7a5c'],
];
const bandColor = (s: number | null | undefined): string =>
  s == null || !Number.isFinite(s) ? '#c9d1d7' : BAND.find((b) => s <= b[0])![2];
const bandName = (s: number | null | undefined): string =>
  s == null || !Number.isFinite(s) ? 'اندازهگیرینشده' : BAND.find((b) => s <= b[0])![1];
const BOUNDARY_QUALITY_FA: Record<string, string> = {
  authoritative: 'مرز رسمی شهرداری',
  confirmed_osm: 'مرز تأییدشده OSM',
  provisional: 'مرز مشتق (پروکسی)',
  unknown: 'مرز نامشخص',
};
const VERDICT_FA: Record<string, string> = {
  bottleneck: 'گلوگاه',
  bottleneck_uncertain: 'گلوگاه نامطمئن',
  no_clear_bottleneck: 'گلوگاه روشنی نیست',
  capacity_deficit: 'کمبود ظرفیت',
  insufficient_links: 'حلقههای ناکافی',
  unequal: 'نابرابر',
  insufficient_n: 'n گروه ناکافی',
  no_significant_inequality: 'اختلاف معنادار نیست',
  overlapping_ci: 'بازهها همپوشان',
  insufficient_data: 'داده ناکافی',
  spatial_signal: 'سیگنال فضایی',
  low_dispersion: 'پراکندگی کم',
};
const STATUS_FA: Record<string, string> = {
  computed: 'محاسبهشده',
  null_no_data: 'اندازهگیرینشده (بیداده)',
  null_quality_block: 'متوقفشده بهدلیل کیفیت',
  suppressed: 'سرکوبشده',
};
const REASON_FA: Record<string, string> = {
  not_implemented: 'هنوز پیادهسازی نشده',
  field_survey_required: 'فقط با پیمایش میدانی قابل سنجش است',
  source_unavailable: 'منبع در دسترس نبود',
  no_data: 'دادهای پیدا نشد',
  insufficient_coverage: 'پوشش داده ناکافی',
  upload_required: 'نیازمند بارگذاری داده',
  computation_error: 'خطای محاسبه',
  not_standardized: 'بدون استانداردسازی',
};
const STAGE_FA: Record<string, string> = {
  queued: 'در صف',
  ingest: 'دریافت داده',
  compute: 'محاسبه شاخصها',
  publish: 'ساخت کارت',
  done: 'پایان',
  failed: 'خطا',
};
const QUEUE_FA: Record<string, string> = {
  actionable: 'قابل اقدام',
  needs_authority_resources: 'نیازمند اختیار/منابع',
};
const ALLOWED_FA: Record<string, string> = {
  data_gap_listing: 'فهرست شکاف داده',
  field_audit_prioritization: 'اولویتبندی ممیزی میدانی',
  low_cost_reversible_decisions: 'تصمیم کمهزینه و برگشتپذیر',
  medium_cost_decisions_for_tier3_indicators: 'تصمیم متوسط فقط برای شاخصهای سطح ۳',
  budget_allocation: 'تخصیص بودجه',
  neighborhood_ranking: 'رتبهبندی محله',
  causal_claims: 'ادعای علّی',
};
const DIM_FA: Record<string, string> = {
  indicator_coverage: 'پوشش شاخص',
  freshness: 'تازگی',
  spatial_coverage: 'پوشش مکانی',
  source_diversity: 'تنوع منبع',
  sample_adequacy: 'کفایت نمونه',
  provenance_quality: 'کیفیت شجرنامه',
};
const WARN_FA: Record<string, string> = {
  no_field_calibration: 'کالیبراسیون میدانی انجام نشده است.',
  boundary_requires_user_confirmation: 'مرز نیازمند تأیید کاربر است.',
  reference_bounds_provisional_normative: 'مرز مرجع استانداردسازی موقت است.',
  naive_expectation_until_peer_model: 'انتظار هر حلقه خام است تا مدل همتا ساخته شود.',
  population_uniform_fallback: 'وزن جمعیتی یکنواخت است؛ جمعیت اندازهگیرینشده.',
};

/* ------------------------------------------------------------- نوع کارت واقعی */
type Num = number | null;
interface KqBlock {
  value?: Num;
  ci?: [number, number];
  n?: number;
  reason?: string;
  label?: string;
}
interface CapitalRow {
  name_fa?: string;
  score: Num;
  status?: string;
  n_valid?: number;
  n_total?: number;
  unmeasured?: string[];
  warnings?: string[];
}
interface ChainLink {
  value: number;
  ci: [number, number];
  tier: number;
  members: string[];
}
interface ChainGap {
  transition: string;
  gap: number;
  ci: [number, number];
  from_value: number;
  to_value: number;
  evidence_tier: number;
}
interface DomainChain {
  name_fa: string;
  links: Record<string, ChainLink | null>;
  gaps: ChainGap[];
  main_bottleneck: string | null;
  main_gap: number | null;
  verdict: string;
  pattern: string | null;
  unmeasured_links: string[];
  warnings: string[];
}
interface Hypothesis {
  id: string;
  text_fa: string;
  support: string[];
  against: string[];
  untested: string[];
}
interface Diagnosis {
  diagnosis_id: string;
  domain_fa: string;
  chain_break_fa: string;
  severity: number;
  gap_ci: [number, number] | null;
  verdict: string;
  population_affected_share: number | null;
  equity: Array<{ ref: string; group: string; disadvantaged: string; eg: number }>;
  evidence_level: number;
  evidence_required: number;
  priority: { P: number; P_eq: number; equity_penalty: number };
  hypotheses: Hypothesis[];
  action_mode: string;
  queue: string;
  filters: Array<{ rule_id: string; action: string; reason_fa: string }>;
  members_low_link: string[];
}
interface DecisionCard {
  diagnosis_id: string;
  '1_problem': string;
  '2_address': { neighborhood: string; domain: string; period: string; groups: string[] | null };
  '4_severity': { gap: number; ci: [number, number] | null; peer_rank: number | null };
  '5_population_affected': number | null;
  '6_equity': unknown;
  '7_evidence_level': { level: number; required_for_cost: number; reason_fa: string };
  '8_hypotheses': Array<{ id: string; text_fa: string; support: string[]; against: string[]; untested: string[] }>;
  '9_intervention': { family_fa: string; examples: string[]; cost_band: string; reversibility: string; mode_fa: string; queue: string };
  '10_test_design': { design: string; baseline_weeks: number; comparison: string; target_indicators: string[] };
  '11_stop_rules': string[];
  '12_owner_and_time': { owners: string[]; review_date: string; note_fa: string | null };
  tone_rule_fa: string;
}
interface DataGap {
  indicator_id: string;
  name_fa: string;
  status: string;
  reason: string | null;
  registry_status: string;
  needs: Array<{ connector: string; need_fa: string; upload_kind: string | null }>;
}
interface IndicatorRow {
  indicator_id: string;
  name_fa: string;
  capital: string;
  chain_link: string | null;
  status: string;
  status_fa: string;
  value_raw: Num;
  raw_unit: string | null;
  value_standardized: Num;
  std_ci?: [Num, Num] | null;
  n: number | null;
  reliability_tier: number;
  source_flag_fa: string;
  null_reason_fa: string | null;
  warnings: string[];
  notes_fa: string | null;
  provenance: { retrieved_at?: string; method_version?: string; connector_versions?: Record<string, string> } | null;
}
interface EquityGroup {
  eg?: number;
  verdict?: string;
  disadvantaged?: string | null;
  groups?: Record<string, { std: Num; n: number; std_ci?: [Num, Num] | null }>;
  eg_top20_bottom20?: number;
  pop_share_below_40?: number;
  hexes?: number;
  note_fa?: string;
  suppressed?: string;
}
interface Card {
  analysis_id: string;
  period: string;
  generated_at: string;
  pipeline_version: string;
  package_version: string;
  summary_fa: string;
  access_level: number;
  reference_bounds_status: string | null;
  hood: {
    name_fa: string;
    boundary_source: string;
    boundary_confidence: Num;
    area_ha: number;
    n_hex: number;
    centroid: [number, number];
    frame_warnings: string[];
  };
  counts: Record<string, number>;
  data_health: { score: number; dimensions: Record<string, number>; verdict_fa: string };
  capitals: Record<string, CapitalRow>;
  indicators: IndicatorRow[];
  sources: Record<string, { ok: boolean; retrieved_at?: string; flags?: string[]; error?: string }>;
  allowed_use: Record<string, boolean | string>;
  global_warnings: string[];
  kqt: { K?: KqBlock; Q?: KqBlock; T?: KqBlock; R?: KqBlock };
  domain_chains?: Record<string, DomainChain> | null;
  diagnoses?: Diagnosis[] | null;
  decision_cards?: DecisionCard[] | null;
  equity?: { by_ref: Record<string, Record<string, EquityGroup>>; unequal: Array<{ ref: string; group: string; disadvantaged: string; eg: number }>; rule_fa: string } | null;
  conflicts?: Array<{ from: string; to: string; reason: string }> | null;
  data_gaps?: DataGap[] | null;
  boundary_sensitivity?: {
    scenarios_m: { restricted: number; extended: number };
    threshold: number;
    by_indicator: Record<string, { base: Num; restricted: Num; extended: Num; max_delta: Num; sensitive: boolean }>;
    sensitive: string[];
    message_fa: string;
    errors?: Record<string, string>;
  } | null;
  evidence_graph_summary?: Record<string, unknown> | null;
}

interface RegistryRow {
  id: string;
  name_fa: string;
  capital: string;
  chain_link?: string | null;
  role?: string;
  status: string;
  method_version?: string;
}
interface AnalysisRow {
  analysis_id: string;
  name_fa: string;
  period: string;
  status: string;
  created_at: string;
}
interface DecisionRow {
  decision_id: string;
  analysis_id: string;
  diagnosis_id?: string | null;
  decision: string;
  decided_at: string;
  decided_by?: string;
  evidence_level?: number | null;
  review_date?: string | null;
  alternatives?: string[];
}

/* --------------------------------------------------------- اجزای کوچک رابط */
function Track({ score, ci }: { score: number | null; ci: [number, number] | null }) {
  const clamp = (v: number) => Math.max(0, Math.min(100, v));
  return (
    <div className="track">
      {ci && (
        <span className="ci" style={{ right: `${clamp(ci[0])}%`, width: `${clamp(ci[1]) - clamp(ci[0])}%` }} />
      )}
      {score != null && (
        <span
          className="pt"
          style={{ right: `${clamp(score)}%`, background: bandColor(score) }}
          title={`${fa(score)}${ci ? ` (${fa(ci[0])}–${fa(ci[1])})` : ''}`}
        />
      )}
    </div>
  );
}

function sourceEntries(
  sources: Card['sources'],
): Array<[string, { ok: boolean; retrieved_at?: string; flags?: string[]; error?: string }]> {
  return sources ? Object.entries(sources) : [];
}

function Empty({ text }: { text: string }) {
  return <div className="empty">{text}</div>;
}

function reasonLabel(reason: string): string {
  if (reason.startsWith('only_')) return `شاخص کافی نیست (${fa(Number(reason.split('_')[1]))} شاخص)`;
  if (reason === 'peer_model_requires_10_neighborhoods') return 'نیازمند ۱۰ محلهٔ همتا';
  if (reason === 'requires_two_periods') return 'نیازمند دو دوره';
  return REASON_FA[reason] || reason;
}

function CardKpi({ label, block }: { label: string; block?: KqBlock }) {
  const value = block?.value ?? null;
  const reason = block?.reason;
  return (
    <div className="kpi">
      <div className="k">{label}</div>
      <div className="v">{block?.label ?? fa(value, 1)}</div>
      <div className="s">
        {value != null && block?.ci ? `بازه ${fa(block.ci[0])}–${fa(block.ci[1])} · ${bandName(value)}` : null}
        {value != null && block?.n != null ? ` · ${fa(block.n)} شاخص` : null}
        {value == null ? (reason ? reasonLabel(reason) : 'اندازهگیرینشده') : null}
      </div>
    </div>
  );
}

/* --------------------------------------------------------------- صفحه اصلی */
type Step = 1 | 2 | 3 | 4 | 5;
type Tab = 'summary' | 'chains' | 'diagnosis' | 'equity' | 'monitor' | 'data' | 'prov';
type AdminTab = 'ready' | 'registry' | 'decisions' | 'history';

const SOURCE_ORDER = ['overpass', 'overpass_jobs', 'openmeteo', 'sentinel', 'landsat', 'ookla'];

export default function NeighborhoodObservatoryPage() {
  const [step, setStep] = useState<Step>(1);
  const [city, setCity] = useState('تهران');
  const [name, setName] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [drawing, setDrawing] = useState(false);
  const [points, setPoints] = useState<Array<[number, number]>>([]);
  const [drawnGeo, setDrawnGeo] = useState<Record<string, unknown> | null>(null);
  const [drawnLabel, setDrawnLabel] = useState<string | null>(null);
  const [pickedBoundary, setPickedBoundary] = useState<SelectedNeighborhood | null>(null);
  const [view, setView] = useState<'technical' | 'public'>('technical');
  const [tab, setTab] = useState<Tab>('summary');
  const [adminTab, setAdminTab] = useState<AdminTab>('ready');
  const [period, setPeriod] = useState('2026Q4');
  const [satellite, setSatellite] = useState(true);
  const [uploads, setUploads] = useState<Partial<Record<UploadKind, UploadResult>>>({});
  const [uploadBusy, setUploadBusy] = useState<UploadKind | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const [health, setHealth] = useState<EngineHealth | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [registry, setRegistry] = useState<RegistryRow[]>([]);
  const [history, setHistory] = useState<AnalysisRow[]>([]);
  const [decisions, setDecisions] = useState<DecisionRow[]>([]);

  const [job, setJob] = useState<EngineJob | null>(null);
  const [card, setCard] = useState<Card | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const [loadingCard, setLoadingCard] = useState(false);
  const runToken = useRef(0);
  const alive = useRef(true);

  const [decisionText, setDecisionText] = useState('');
  const [decisionDiag, setDecisionDiag] = useState('');
  const [decisionReview, setDecisionReview] = useState('');
  const [decisionAlt, setDecisionAlt] = useState('');
  const [decisionBusy, setDecisionBusy] = useState(false);

  const refreshHistory = useCallback(async () => {
    try {
      setHistory((await engine.listAnalyses()) as unknown as AnalysisRow[]);
    } catch {
      /* سابقه اختیاری است؛ خطا در بنر موتور دیده می‌شود */
    }
  }, []);

  const refreshDecisions = useCallback(async () => {
    try {
      setDecisions((await engine.decisions()) as unknown as DecisionRow[]);
    } catch {
      /* خالی می‌ماند */
    }
  }, []);

  const checkHealth = useCallback(async () => {
    try {
      const h = await engine.health();
      setHealth(h);
      setHealthError(null);
      try {
        setRegistry((await engine.registry()) as unknown as RegistryRow[]);
      } catch {
        setRegistry([]);
      }
    } catch (error) {
      setHealth({
        ok: false,
        indicators: 0,
      });
      setHealthError(error instanceof Error ? error.message : 'موتور در دسترس نیست.');
    }
  }, []);

  useEffect(() => {
    alive.current = true;
    void checkHealth();
    void refreshHistory();
    void refreshDecisions();
    return () => {
      alive.current = false;
      runToken.current += 1;
    };
  }, [checkHealth, refreshHistory, refreshDecisions]);

  /* --------------------------------------------------------- هندسهٔ مرز فعال */
  const polygonFromPoints = (): Record<string, unknown> | null => {
    if (points.length < 3) return null;
    const ring = points.map(([lat, lng]) => [lng, lat]);
    ring.push(ring[0]);
    return { type: 'Polygon', coordinates: [ring] };
  };

  const activeGeometry: Record<string, unknown> | null = drawnGeo ?? polygonFromPoints() ?? pickedBoundary?.geometry ?? null;
  const activeKind: 'drawn' | 'picked' | null = drawnGeo || points.length >= 3 ? 'drawn' : pickedBoundary ? 'picked' : null;
  const activeName = drawnLabel || pickedBoundary?.name || name || 'محدودهٔ بدون نام';

  const selectBoundary = (value: SelectedNeighborhood) => {
    setPickedBoundary(value);
    setName(value.name);
    setCity(value.city);
    setDrawnGeo(null);
    setDrawnLabel(null);
    setPoints([]);
    setDrawing(false);
    setConfirmed(false);
    setCard(null);
    setJob(null);
    setRunError(null);
    if (step === 1) setStep(2);
  };

  const dropBoundary = () => {
    setPickedBoundary(null);
    setDrawnGeo(null);
    setDrawnLabel(null);
    setPoints([]);
    setConfirmed(false);
    setCard(null);
    setJob(null);
    setRunError(null);
  };

  const loadGeoJson = async (file: File) => {
    setUploadError(null);
    try {
      const parsed = JSON.parse(await file.text()) as {
        type?: string;
        geometry?: unknown;
        features?: Array<{ geometry?: unknown }>;
      };
      let geometry: unknown = parsed;
      if (parsed.type === 'Feature') geometry = parsed.geometry;
      else if (parsed.type === 'FeatureCollection') geometry = parsed.features?.[0]?.geometry;
      const geom = geometry as { type?: string } | null;
      if (!geom || (geom.type !== 'Polygon' && geom.type !== 'MultiPolygon')) {
        throw new Error('فایل باید هندسهٔ Polygon یا MultiPolygon داشته باشد.');
      }
      setDrawnGeo(geometry as Record<string, unknown>);
      setDrawnLabel(file.name);
      setPoints([]);
      setDrawing(false);
      setConfirmed(false);
      setCard(null);
      setJob(null);
    } catch (error) {
      setDrawnGeo(null);
      setDrawnLabel(null);
      setUploadError(error instanceof Error ? error.message : 'فایل GeoJSON خوانده نشد.');
    }
  };

  /* ------------------------------------------------------------- بارگذاری فایل */
  const handleUpload = async (kind: UploadKind, file: File) => {
    setUploadBusy(kind);
    setUploadError(null);
    try {
      const result = await engine.upload(kind, file);
      setUploads((prev) => ({ ...prev, [kind]: result }));
    } catch (error) {
      setUploads((prev) => {
        const next = { ...prev };
        delete next[kind];
        return next;
      });
      setUploadError(`${UPLOAD_KIND_FA[kind]}: ${error instanceof Error ? error.message : 'بارگذاری ناموفق بود.'}`);
    } finally {
      setUploadBusy(null);
    }
  };

  const uploadCount = Object.keys(uploads).length;

  /* ---------------------------------------------------------------- اجرای تحلیل */
  const runAnalysis = async () => {
    if (!activeGeometry) {
      setRunError('مرزی انتخاب یا ترسیم نشده است. ابتدا مرز را تأیید کنید.');
      return;
    }
    if (!period.trim()) {
      setRunError('دوره را پر کنید (نمونه: 2026Q4).');
      return;
    }
    const uploadMap: Record<string, string> = {};
    for (const kind of UPLOAD_KINDS) {
      const result = uploads[kind];
      if (result) uploadMap[kind] = result.upload_id;
    }
    const token = ++runToken.current;
    setRunError(null);
    setCard(null);
    setJob({ job_id: '…', stage: 'queued', progress: 0 });
    setStep(3);
    try {
      const sources = LIVE_SOURCES.filter((s) => (s === 'sentinel' ? satellite : true));
      let current = await engine.createAnalysis({
        name_fa: activeName,
        period: period.trim(),
        boundary_geojson: activeGeometry,
        boundary_source: activeKind === 'drawn' ? 'user_drawn' : pickedBoundary?.quality || 'unknown',
        boundary_confidence:
          activeKind === 'picked'
            ? pickedBoundary?.quality === 'authoritative'
              ? 0.95
              : pickedBoundary?.quality === 'confirmed_osm'
                ? 0.8
                : 0.5
            : null,
        include_sentinel: satellite,
        sensitivity: true,
        sources: [...sources],
        uploads: uploadMap,
        aliases: pickedBoundary ? [pickedBoundary.name] : undefined,
      });
      if (token !== runToken.current) return;
      setJob(current);
      for (let i = 0; i < 200; i += 1) {
        if (token !== runToken.current || !alive.current) return;
        if (current.stage === 'done' || current.stage === 'failed') break;
        await new Promise((resolve) => window.setTimeout(resolve, 1500));
        if (token !== runToken.current || !alive.current) return;
        current = await engine.job(current.job_id);
        setJob(current);
      }
      if (current.stage === 'failed') {
        setRunError(current.error || 'اجرای تحلیل ناموفق بود.');
        return;
      }
      if (current.stage !== 'done' || !current.analysis_id) {
        setRunError('زمان انتظار تمام شد. وضعیت کار را دوباره بررسی کنید.');
        return;
      }
      setLoadingCard(true);
      const data = (await engine.card(current.analysis_id, 4)) as unknown as Card;
      if (token !== runToken.current) return;
      setCard(data);
      setTab('summary');
      setStep(4);
      void refreshHistory();
      void refreshDecisions();
    } catch (error) {
      setRunError(error instanceof EngineError || error instanceof Error ? error.message : 'اجرای تحلیل ناموفق بود.');
    } finally {
      setLoadingCard(false);
    }
  };

  const openFromHistory = async (analysisId: string) => {
    setRunError(null);
    setLoadingCard(true);
    try {
      const data = (await engine.card(analysisId, 4)) as unknown as Card;
      setCard(data);
      setName(data.hood.name_fa);
      setTab('summary');
      setStep(4);
      setJob(null);
    } catch (error) {
      setRunError(error instanceof Error ? error.message : 'بازخوانی کارت ناموفق بود.');
    } finally {
      setLoadingCard(false);
    }
  };

  const logDecision = async () => {
    if (!card || !decisionText.trim()) return;
    setDecisionBusy(true);
    try {
      await engine.logDecision({
        analysis_id: card.analysis_id,
        diagnosis_id: decisionDiag || null,
        decision: decisionText.trim(),
        evidence_level: 4,
        alternatives: decisionAlt
          .split('\n')
          .map((x) => x.trim())
          .filter(Boolean),
        decided_by: 'مدیر رصدخانه',
        review_date: decisionReview || null,
      });
      setDecisionText('');
      setDecisionAlt('');
      setDecisionReview('');
      setDecisionDiag('');
      await refreshDecisions();
    } catch (error) {
      setRunError(error instanceof Error ? error.message : 'ثبت تصمیم ناموفق بود.');
    } finally {
      setDecisionBusy(false);
    }
  };

  const tabs: Array<{ id: Tab; label: string; tech?: boolean }> = [
    { id: 'summary', label: 'خلاصه' },
    { id: 'chains', label: 'زنجیره‌ها', tech: true },
    { id: 'diagnosis', label: 'تشخیص و تجویز', tech: true },
    { id: 'equity', label: 'عدالت', tech: true },
    { id: 'monitor', label: 'پایش', tech: true },
    { id: 'data', label: 'شکاف داده' },
    { id: 'prov', label: 'شجرنامه', tech: true },
  ];
  const visibleTabs = tabs.filter((t) => !(view === 'public' && t.tech));
  const engineReady = health?.ok === true;
  const jobSourceRows: Array<[string, { ok: boolean; error?: string }]> = job?.sources
    ? Object.entries(job.sources)
    : [];
  const stages: EngineJob['stage'][] = ['queued', 'ingest', 'compute', 'publish', 'done'];
  const currentStageIndex = job ? stages.indexOf(job.stage) : -1;

  return (
    <div className="nvo">
      <header className="top">
        <div className="brand">
          <span className="logo">◈</span> رصدخانه مجازی محله
        </div>
        <div className="top-meta">
          <span className={`eng-dot ${engineReady ? 'ok' : 'off'}`} />
          <span className="muted">
            {healthError
              ? 'موتور تحلیلی در دسترس نیست'
              : engineReady
                ? `موتور تحلیلی آماده · ${fa(health?.indicators ?? 0)} شاخص`
                : 'در حال بررسی موتور…'}
          </span>
          <span className="badge">مرز محلات: شهرداری تهران · OSM کرج · مشتق خمین</span>
        </div>
      </header>

      <main className="layout">
        <aside className="side">
          <nav className="steps">
            {([1, 2, 3, 4] as Step[]).map((s) => (
              <button
                key={s}
                className={`step ${step === s ? 'active' : ''} ${step > s ? 'done' : ''}`}
                onClick={() => setStep(s)}
              >
                {['۱. محله', '۲. مرز', '۳. اجرا', '۴. کارت تصمیم'][s - 1]}
              </button>
            ))}
            <button className={`step ${step === 5 ? 'active' : ''}`} onClick={() => setStep(5)}>
              مدیریت
            </button>
          </nav>

          {healthError && (
            <div className="eng-banner err">
              <AlertTriangle size={14} /> {healthError}
              <button className="btn small ghost" onClick={() => void checkHealth()}>
                بررسی دوباره
              </button>
            </div>
          )}

          {step === 1 && (
            <section className="panel">
              <h2>انتخاب محله</h2>
              <label>
                شهر
                <input value={city} onChange={(e) => setCity(e.target.value)} autoComplete="off" />
              </label>
              <div className="mini city-quick">
                {['تهران', 'کرج', 'خمین'].map((item) => (
                  <button key={item} type="button" className={city === item ? 'on' : ''} onClick={() => setCity(item)}>
                    {item}
                  </button>
                ))}
              </div>
              <label>
                نام محله
                <input value={name} onChange={(e) => setName(e.target.value)} placeholder="مثلاً نارمک" autoComplete="off" />
              </label>
              <div className="row">
                <button className="btn primary" onClick={() => setStep(2)}>
                  یافتن مرز
                </button>
                <button
                  className="btn"
                  onClick={() => {
                    setDrawing(true);
                    setStep(2);
                  }}
                >
                  رسم دستی مرز
                </button>
              </div>
              <p className="hint">
                محله را از جست‌وجوی نقشه یا با کلیک روی مرز انتخاب کنید. مرز انتخاب‌شده همان هندسه‌ای است که به موتور تحلیلی
                فرستاده می‌شود. هیچ تحلیلی بدون تأیید مرز اجرا نمی‌شود.
              </p>
              <div className="summary">
                محلهٔ فعلی: «{name || '—'}» در {city}. تحلیل روی مرز انتخاب‌شده از سرویس مکانی همین پلتفرم اجرا می‌شود.
              </div>
            </section>
          )}

          {step === 2 && (
            <section className="panel">
              <h2>تأیید مرز</h2>
              <div className="cards">
                {pickedBoundary ? (
                  <div className="cand sel">
                    <div className="t">
                      {pickedBoundary.name} — {BOUNDARY_QUALITY_FA[pickedBoundary.quality]}
                    </div>
                    <div className="m">
                      مساحت {fa(pickedBoundary.areaKm2, 2)} کیلومتر مربع · {pickedBoundary.city}
                      {pickedBoundary.province ? `، ${pickedBoundary.province}` : ''}
                    </div>
                    {pickedBoundary.quality === 'provisional' && (
                      <div className="warn">⚠ این مرز مشتق است؛ نتیجه تحلیل به مرز حساس است.</div>
                    )}
                    {pickedBoundary.quality === 'confirmed_osm' && (
                      <div className="warn">مرز از OSM تأیید شده است؛ مالکیت رسمی آن را پیش از تصمیم بررسی کنید.</div>
                    )}
                    <button className="btn small ghost" onClick={dropBoundary}>
                      حذف این مرز
                    </button>
                  </div>
                ) : (
                  <div className="cand">
                    <div className="t">محله‌ای انتخاب نشده است</div>
                    <div className="m">یک محله را از جست‌وجوی نقشه یا با کلیک روی مرز انتخاب کنید، یا مرز را رسم/بارگذاری کنید.</div>
                  </div>
                )}
                {(drawnGeo || points.length > 0) && (
                  <div className="cand sel">
                    <div className="t">مرز ترسیمی/بارگذاری‌شده — {drawnLabel || `${fa(points.length)} رأس`}</div>
                    <div className="m">منبع: {drawnGeo ? 'فایل GeoJSON کاربر' : 'ترسیم دستی کاربر'} · سامانهٔ WGS84</div>
                  </div>
                )}
              </div>

              <div className="draw-box">
                <h3>رسم یا بارگذاری مرز</h3>
                <div className="row">
                  <button className="btn" onClick={() => setDrawing(true)}>
                    شروع رسم
                  </button>
                  <button className="btn" disabled={points.length < 3} onClick={() => setDrawing(false)}>
                    بستن چندضلعی
                  </button>
                  <button
                    className="btn ghost"
                    onClick={() => {
                      setPoints([]);
                      setDrawnGeo(null);
                      setDrawnLabel(null);
                      setDrawing(false);
                      setConfirmed(false);
                    }}
                  >
                    پاک کردن
                  </button>
                </div>
                <label className="file">
                  بارگذاری GeoJSON مرز
                  <input
                    type="file"
                    accept=".geojson,.json,application/geo+json"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      if (file) void loadGeoJson(file);
                    }}
                  />
                </label>
                {uploadError && <div className="warn">{uploadError}</div>}
                <p className="hint">برای رسم، روی نقشه کلیک کنید تا رأس‌ها اضافه شوند؛ سپس «بستن چندضلعی».</p>
              </div>

              <div className="draw-box">
                <h3>ویرایش رأس‌های مرز</h3>
                <div className="row">
                  <button className="btn ghost" disabled={points.length === 0} onClick={() => setPoints((p) => p.slice(0, -1))}>
                    واگرد
                  </button>
                  <button className="btn ghost" disabled={points.length === 0} onClick={() => setPoints([])}>
                    پاک کردن رأس‌ها
                  </button>
                </div>
                <p className="hint">هر کلیک روی نقشه یک رأس اضافه می‌کند. با «واگرد» آخرین رأس حذف می‌شود.</p>
              </div>

              <div className="summary">
                {activeGeometry
                  ? `${activeName} · ${activeKind === 'picked' ? pickedBoundary?.city : 'مرز کاربر'} — ${
                      activeKind === 'picked' ? BOUNDARY_QUALITY_FA[pickedBoundary?.quality || 'unknown'] : 'مرز ترسیمی'
                    }${pickedBoundary?.areaKm2 != null && activeKind === 'picked' ? ` · مساحت ${fa(pickedBoundary.areaKm2, 2)} کیلومتر مربع` : ''}`
                  : 'مرزی انتخاب نشده است؛ برای ادامه یک محله یا یک مرز ترسیمی انتخاب کنید.'}
              </div>
              <button className="btn primary wide" disabled={!activeGeometry || confirmed} onClick={() => setConfirmed(true)}>
                {confirmed ? 'مرز تأیید شده است' : 'تأیید این مرز'}
              </button>
              {confirmed && (
                <button className="btn primary wide" onClick={() => setStep(3)}>
                  ادامه به اجرای تحلیل
                </button>
              )}
            </section>
          )}

          {step === 3 && (
            <section className="panel">
              <h2>اجرای تحلیل</h2>
              <div className="summary">
                مرز: {activeName}
                {pickedBoundary ? ` · ${BOUNDARY_QUALITY_FA[pickedBoundary.quality]}` : ' · مرز کاربر'}
                {confirmed ? ' · تأییدشده' : ' · تأییدنشده'}
              </div>
              {!confirmed && <div className="warn">مرز تأیید نشده است. در گام ۲ آن را تأیید کنید.</div>}

              <div className="grid2">
                <label>
                  دوره
                  <input value={period} onChange={(e) => setPeriod(e.target.value)} placeholder="2026Q4" />
                </label>
                <label>
                  سطح دسترسی کارت
                  <input value="۴ — تحلیلی" readOnly />
                </label>
              </div>

              <label className="check">
                <input type="checkbox" checked={satellite} onChange={(e) => setSatellite(e.target.checked)} /> پوشش سبز
                Sentinel-2 و دمای Landsat
              </label>

              <details className="bundle" open>
                <summary>
                  بسته داده (اختیاری) <span className="st">{fa(uploadCount)} فایل بارگذاری‌شده</span>
                </summary>
                <p className="hint">
                  فایل هنگام بارگذاری اعتبارسنجی می‌شود. فایل نبود، شاخص‌های وابسته «داده ناکافی» می‌گیرند؛ هیچ عددی فرض
                  نمی‌شود.
                </p>
                <div className="bundle-list">
                  {UPLOAD_KINDS.map((kind) => {
                    const result = uploads[kind];
                    return (
                      <div className="upl-row" key={kind}>
                        <div>
                          <div>{UPLOAD_KIND_FA[kind]}</div>
                          {result ? (
                            <div className="bandtag">
                              ✓ {result.upload_id}
                              {result.flags.length ? ` · پرچم: ${result.flags.join('، ')}` : ''}
                            </div>
                          ) : (
                            <div className="bandtag">— بارگذاری نشده</div>
                          )}
                        </div>
                        <label className="icon-file">
                          {uploadBusy === kind ? <Loader2 size={13} className="spin" /> : <Upload size={13} />}
                          <input
                            type="file"
                            onChange={(e) => {
                              const file = e.target.files?.[0];
                              if (file) void handleUpload(kind, file);
                            }}
                            hidden
                          />
                        </label>
                      </div>
                    );
                  })}
                </div>
                {uploadError && <div className="warn">{uploadError}</div>}
              </details>

              <div className="src-grid">
                {SOURCE_ORDER.map((source) => {
                  const status = job?.sources?.[source];
                  const live = LIVE_SOURCES.includes(source as (typeof LIVE_SOURCES)[number]);
                  return (
                    <div
                      className={`src-item ${status ? (status.ok ? 'ok' : 'bad') : live && (source !== 'sentinel' || satellite) ? 'wait' : 'off'}`}
                      key={source}
                    >
                      <span className="dot" />
                      <span>{SOURCE_FA[source] || source}</span>
                    </div>
                  );
                })}
              </div>

              <button className="btn primary wide" onClick={() => void runAnalysis()} disabled={!confirmed || !engineReady || job?.stage === 'ingest' || job?.stage === 'compute' || job?.stage === 'queued'}>
                اجرای تحلیل
              </button>

              {job && (
                <div className="status">
                  {job.stage === 'failed'
                    ? 'اجرا ناموفق بود.'
                    : job.stage === 'done'
                      ? `تحلیل کامل شد · ${job.analysis_id ?? ''}`
                      : `در حال اجرا: ${STAGE_FA[job.stage] || job.stage} — ${fa(job.progress)}٪`}
                  <div className="bar">
                    <i style={{ width: `${job.progress}%` }} />
                  </div>
                  <div className="stages">
                    {stages.map((s, i) => (
                      <span key={s} className={i <= currentStageIndex ? 'on' : ''}>
                        {STAGE_FA[s]}
                      </span>
                    ))}
                  </div>
                  {jobSourceRows.length > 0 && (
                    <div className="bandtag">
                      منابع: {jobSourceRows.map(([k, v]) => `${k}: ${v.ok ? 'ok' : v.error || 'خطا'}`).join(' · ')}
                    </div>
                  )}
                </div>
              )}
              {loadingCard && <div className="status">بارگذاری کارت…</div>}
              {runError && <div className="err">{runError}</div>}
            </section>
          )}

          {step === 4 && (
            <section className="panel">
              {card ? (
                <>
                  <div className="card-head">
                    <h2 style={{ margin: 0 }}>کارت تصمیم — {card.hood.name_fa}</h2>
                    <div className="seg">
                      <button className={view === 'technical' ? 'on' : ''} onClick={() => setView('technical')}>
                        فنی
                      </button>
                      <button className={view === 'public' ? 'on' : ''} onClick={() => setView('public')}>
                        عمومی
                      </button>
                    </div>
                  </div>
                  <div className="bandtag">
                    {card.analysis_id} · دوره {card.period} · ساخته‌شده {faDate(card.generated_at)} · سطح {fa(card.access_level)}
                  </div>

                  <nav className="tabs">
                    {visibleTabs.map((t) => (
                      <button key={t.id} className={tab === t.id ? 'on' : ''} onClick={() => setTab(t.id)}>
                        {t.label}
                      </button>
                    ))}
                  </nav>

                  <div className="tab-body">
                    {view === 'public' && (
                      <p className="hint">نسخهٔ عمومی: راه‌حل‌محور، بدون رتبه‌بندی محله‌ها و بدون لایهٔ ریزدانهٔ محرومیت.</p>
                    )}
                    {renderTab(tab, card, view)}
                  </div>

                  <div className="downloads">
                    <a className="btn small" href={engine.cardHtmlUrl(card.analysis_id)} target="_blank" rel="noreferrer">
                      کارت (HTML)
                    </a>
                    <a className="btn small" href={engine.cardJsonUrl(card.analysis_id)} target="_blank" rel="noreferrer">
                      کارت (JSON)
                    </a>
                    <a className="btn small" href={engine.hexesUrl(card.analysis_id)} target="_blank" rel="noreferrer">
                      سلول‌ها (GeoJSON)
                    </a>
                  </div>
                </>
              ) : (
                <div className="empty">کارتی بارگذاری نشده است. تحلیل را در گام ۳ اجرا کنید یا از سابقه باز کنید.</div>
              )}
            </section>
          )}

          {step === 5 && (
            <section className="panel">
              <h2>مدیریت</h2>
              <nav className="tabs">
                {(
                  [
                    ['ready', 'آمادگی'],
                    ['registry', 'رجیستری'],
                    ['decisions', 'تصمیم‌ها'],
                    ['history', 'سابقهٔ تحلیل‌ها'],
                  ] as Array<[AdminTab, string]>
                ).map(([id, label]) => (
                  <button key={id} className={adminTab === id ? 'on' : ''} onClick={() => setAdminTab(id)}>
                    {label}
                  </button>
                ))}
              </nav>
              <div className="tab-body">
                {adminTab === 'ready' && (
                  <>
                    <div className="row">
                      <button
                        className="btn small"
                        onClick={() => {
                          void checkHealth();
                          void refreshHistory();
                          void refreshDecisions();
                        }}
                      >
                        <RefreshCw size={12} /> بررسی دوباره
                      </button>
                    </div>
                    <div className={`verdict ${engineReady ? 'v-pass' : 'v-block'}`}>
                      {engineReady ? (
                        <>
                          <CheckCircle2 size={13} /> موتور آماده است · {fa(health?.indicators ?? 0)} شاخص در رجیستری ·{' '}
                          {fa(registry.filter((r) => r.status === 'implemented').length)} پیاده‌شده
                        </>
                      ) : (
                        <>موتور آماده نیست{healthError ? ` — ${healthError}` : ''}</>
                      )}
                    </div>
                    <div className="kv">
                      <span>آدرس موتور</span>
                      <span dir="ltr">/mahat</span>
                      <span>تحلیل‌های ذخیره‌شده</span>
                      <span>{fa(history.length)}</span>
                      <span>تصمیم‌های ثبت‌شده</span>
                      <span>{fa(decisions.length)}</span>
                      <span>کارت باز</span>
                      <span>{card ? `${card.analysis_id} (${faDate(card.generated_at)})` : '—'}</span>
                    </div>
                    {card && (
                      <>
                        <h3>وضعیت منابع آخرین کارت</h3>
                        {sourceEntries(card.sources).map(([key, value]) => (
                          <div className="chk" key={key}>
                            <span className={value.ok ? 's-ok' : 's-fail'}>{value.ok ? '✓' : '✗'}</span>
                            <div>
                              <b>{SOURCE_FA[key] || key}</b> — {value.ok ? 'دریافت شد' : value.error || 'خطا'}
                              <br />
                              <span className="bandtag">{value.retrieved_at ? faDate(value.retrieved_at) : '—'}</span>
                            </div>
                          </div>
                        ))}
                      </>
                    )}
                  </>
                )}

                {adminTab === 'registry' && (
                  <>
                    <p className="hint">رجیستری شاخص‌ها از سرویس موتور خوانده می‌شود.</p>
                    <table>
                      <thead>
                        <tr>
                          <th>شناسه</th>
                          <th>نام</th>
                          <th>سرمایه</th>
                          <th>حلقه</th>
                          <th>وضعیت</th>
                        </tr>
                      </thead>
                      <tbody>
                        {registry.map((row) => (
                          <tr key={row.id}>
                            <td dir="ltr" style={{ textAlign: 'right', fontSize: 11 }}>
                              {row.id}
                            </td>
                            <td>{row.name_fa}</td>
                            <td>{CAPITAL_FA[row.capital] || row.capital}</td>
                            <td>{row.chain_link ? RING[row.chain_link] || row.chain_link : '—'}</td>
                            <td>{row.status}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {registry.length === 0 && <Empty text="رجیستری بارگذاری نشد." />}
                  </>
                )}

                {adminTab === 'decisions' && (
                  <>
                    <div className="form">
                      <b>ثبت تصمیم</b>
                      <textarea
                        placeholder="شرح تصمیم"
                        value={decisionText}
                        onChange={(e) => setDecisionText(e.target.value)}
                      />
                      <label>
                        تشخیص مرتبط
                        <select value={decisionDiag} onChange={(e) => setDecisionDiag(e.target.value)}>
                          <option value="">—</option>
                          {(card?.diagnoses || []).map((d) => (
                            <option key={d.diagnosis_id} value={d.diagnosis_id}>
                              {d.diagnosis_id} · {d.domain_fa}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        گزینه‌های ردشده (هر خط یکی)
                        <textarea value={decisionAlt} onChange={(e) => setDecisionAlt(e.target.value)} />
                      </label>
                      <label>
                        تاریخ بازبینی
                        <input type="date" value={decisionReview} onChange={(e) => setDecisionReview(e.target.value)} />
                      </label>
                      <button className="btn primary" disabled={!card || !decisionText.trim() || decisionBusy} onClick={() => void logDecision()}>
                        ثبت
                      </button>
                      {!card && <p className="hint">برای اتصال تصمیم به تحلیل، اول یک کارت باز کنید.</p>}
                    </div>
                    {decisions.map((row) => (
                      <div className="item" key={row.decision_id}>
                        <div className="t">{row.decision}</div>
                        <div className="m">
                          {faDate(row.decided_at)} · {row.decided_by || '—'} · تحلیل {row.analysis_id}
                          {row.diagnosis_id ? ` · تشخیص ${row.diagnosis_id}` : ''}
                          {row.review_date ? ` · بازبینی ${row.review_date}` : ''}
                        </div>
                        {row.alternatives?.length ? <div className="bandtag">ردشده: {row.alternatives.join('، ')}</div> : null}
                      </div>
                    ))}
                    {decisions.length === 0 && <Empty text="تصمیمی ثبت نشده است." />}
                  </>
                )}

                {adminTab === 'history' && (
                  <>
                    <p className="hint">فهرست تحلیل‌های ذخیره‌شده در سرویس. هر ردیف را باز کنید تا کارت کامل آن دیده شود.</p>
                    <table>
                      <thead>
                        <tr>
                          <th>شناسه</th>
                          <th>محله</th>
                          <th>دوره</th>
                          <th>ساخته‌شده</th>
                          <th />
                        </tr>
                      </thead>
                      <tbody>
                        {history.map((row) => (
                          <tr key={row.analysis_id}>
                            <td dir="ltr" style={{ textAlign: 'right', fontSize: 11 }}>
                              {row.analysis_id}
                            </td>
                            <td>{row.name_fa}</td>
                            <td>{row.period}</td>
                            <td>{faDate(row.created_at)}</td>
                            <td>
                              <button className="btn small ghost" onClick={() => void openFromHistory(row.analysis_id)}>
                                باز کردن
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {history.length === 0 && <Empty text="تحلیلی ذخیره نشده است." />}
                    {runError && <div className="err">{runError}</div>}
                  </>
                )}
              </div>
            </section>
          )}
        </aside>

        <section className="mapwrap">
          <div id="map">
            <ObservatoryMap
              drawing={drawing}
              points={points}
              selectedName={name}
              city={city}
              onCityChange={setCity}
              onAddPoint={(p) => setPoints((prev) => [...prev, p])}
              onSelectNeighborhood={selectBoundary}
            />
          </div>
          <div className="map-note">
            <span>
              {drawing
                ? `حالت ترسیم: روی نقشه کلیک کنید تا رأس اضافه شود (${fa(points.length)} نقطه)`
                : pickedBoundary
                  ? `مرز انتخاب‌شده: ${pickedBoundary.name} — ${pickedBoundary.city}${pickedBoundary.areaKm2 != null ? ` · ${fa(pickedBoundary.areaKm2, 2)} کیلومتر مربع` : ''}`
                  : `${name || '—'} · ${city} — مرزی انتخاب نشده`}
            </span>
          </div>
        </section>
      </main>
    </div>
  );
}

/* ------------------------------------------------------------- تب‌های کارت */
function renderTab(tab: Tab, card: Card, view: 'technical' | 'public') {
  if (tab === 'summary') return <SummaryTab card={card} view={view} />;
  if (tab === 'chains') return <ChainsTab card={card} />;
  if (tab === 'diagnosis') return <DiagnosisTab card={card} />;
  if (tab === 'equity') return <EquityTab card={card} />;
  if (tab === 'monitor') return <MonitorTab card={card} />;
  if (tab === 'data') return <DataTab card={card} />;
  return <ProvTab card={card} />;
}

function SummaryTab({ card, view }: { card: Card; view: 'technical' | 'public' }) {
  const kqt = card.kqt || {};
  const counts = card.counts || {};
  const allowed = Object.entries(card.allowed_use || {}).filter(([k]) => k !== 'note_fa');
  return (
    <>
      <div className="kpis">
        <CardKpi label="K — ظرفیت و دسترسی" block={kqt.K} />
        <CardKpi label="Q — کیفیت محقق‌شده" block={kqt.Q} />
        <CardKpi label="T — توان تبدیل" block={kqt.T} />
        <CardKpi label="R — بازتولید" block={kqt.R} />
      </div>

      <div className="summary">{card.summary_fa}</div>

      <div className="kpis">
        <div className="kpi">
          <div className="k">سلامت داده</div>
          <div className="v">{fa(card.data_health?.score, 1)}</div>
          <div className="s">{card.data_health?.verdict_fa}</div>
        </div>
        <div className="kpi">
          <div className="k">شبکهٔ محاسبه</div>
          <div className="v">{fa(card.hood?.n_hex)}</div>
          <div className="s">
            مساحت {fa(card.hood?.area_ha, 1)} هکتار · مرکز{' '}
            {card.hood?.centroid ? `${fa(card.hood.centroid[1], 4)}، ${fa(card.hood.centroid[0], 4)}` : '—'}
          </div>
        </div>
      </div>

      {view === 'technical' && (
        <>
          <h3>نیمرخ هشت سرمایه</h3>
          <div className="prof">
            {Object.entries(card.capitals || {}).map(([key, row]) => (
              <div className="prow" key={key}>
                <div>
                  {row.name_fa || CAPITAL_FA[key] || key}
                  <div className="bandtag">
                    {row.status === 'computed' ? bandName(row.score) : 'اندازه‌گیری‌نشده'} · پوشش {fa(row.n_valid)}/{fa(row.n_total)}
                  </div>
                </div>
                <Track score={row.score} ci={null} />
                <div>{fa(row.score, 1)}</div>
              </div>
            ))}
          </div>

          <h3>ابعاد سلامت داده</h3>
          <div className="prof">
            {Object.entries(card.data_health?.dimensions || {}).map(([key, value]) => (
              <div className="prow" key={key}>
                <div>{DIM_FA[key] || key}</div>
                <Track score={value * 100} ci={null} />
                <div>{fa(value * 100)}٪</div>
              </div>
            ))}
          </div>

          <h3>شمارش شاخص‌ها</h3>
          <table>
            <tbody>
              {Object.entries(counts).map(([key, value]) => (
                <tr key={key}>
                  <td>
                    {{
                      total: 'کل',
                      computed: 'محاسبه‌شده',
                      computed_unstandardized: 'بدون استانداردسازی',
                      field: 'میدانی',
                      computed_proxy: 'پروکسی/مدل‌شده',
                      quality_blocked: 'متوقف با کیفیت',
                      not_measured: 'اندازه‌گیری‌نشده',
                      field_only: 'فقط با پیمایش میدانی',
                    }[key] || key}
                  </td>
                  <td>{fa(value)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <h3>مجاز استفاده</h3>
          {allowed.map(([key, value]) => (
            <div className="item" key={key}>
              <span className="m">
                {value ? '✓' : '✗'} {ALLOWED_FA[key] || key}
              </span>
            </div>
          ))}
          {typeof card.allowed_use?.note_fa === 'string' && <p className="hint">{card.allowed_use.note_fa}</p>}
        </>
      )}

      {card.global_warnings?.length > 0 && (
        <>
          <h3>هشدارهای کلی</h3>
          {card.global_warnings.map((warning) => (
            <div className="warn" key={warning}>
              ⚠ {WARN_FA[warning] || warning}
            </div>
          ))}
        </>
      )}
    </>
  );
}

function ChainsTab({ card }: { card: Card }) {
  const chains = card.domain_chains ? Object.entries(card.domain_chains) : [];
  if (!chains.length) {
    return <Empty text="زنجیرهٔ دامنه‌ای ساخته نشد؛ برای ساخت زنجیره، شاخص‌های حلقه‌های C تا O باید محاسبه شوند." />;
  }
  const gapRows = chains.flatMap(([, chain]) =>
    chain.gaps.filter((g) => g.gap >= 0.1).map((g) => ({ ...g, domain: chain.name_fa })),
  );
  return (
    <>
      <table>
        <thead>
          <tr>
            <th>دامنه</th>
            {RING_KEYS.map((r) => (
              <th key={r}>
                {r}
                <br />
                <span className="bandtag">{RING[r]}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {chains.map(([key, chain]) => (
            <tr key={key}>
              <td>
                {chain.name_fa}
                <br />
                <span className="bandtag">{VERDICT_FA[chain.verdict] || chain.verdict}</span>
              </td>
              {RING_KEYS.map((r) => {
                const link = chain.links[r];
                return (
                  <td
                    key={r}
                    className="sc"
                    style={{ background: link ? `${bandColor(link.value)}55` : '#f3f5f7' }}
                    title={link ? `بازه ${fa(link.ci[0])}–${fa(link.ci[1])} · سطح ${fa(link.tier)}` : 'اندازه‌گیری‌نشده'}
                  >
                    {link ? fa(link.value) : '—'}
                    {!link && (
                      <>
                        <br />
                        <span className="st">ناکافی</span>
                      </>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>

      {chains.map(([key, chain]) => (
        <div className="item" key={`${key}-sum`}>
          <div className="t">{chain.name_fa}</div>
          <div className="m">
            حکم: {VERDICT_FA[chain.verdict] || chain.verdict}
            {chain.main_bottleneck ? ` · گلوگاه اصلی: ${chain.main_bottleneck} (${fa((chain.main_gap ?? 0) * 100)}٪)` : ''}
            {chain.unmeasured_links.length ? ` · حلقه‌های بی‌داده: ${chain.unmeasured_links.map((x) => RING[x] || x).join('، ')}` : ''}
          </div>
          <div className="bandtag">
            {chain.warnings.map((w) => WARN_FA[w] || w).join(' · ')}
          </div>
        </div>
      ))}

      <h3>شکاف‌های مهم زنجیره (≥ ۱۰٪)</h3>
      {gapRows.length ? (
        gapRows
          .sort((a, b) => b.gap - a.gap)
          .map((g) => (
            <div className="item" key={`${g.domain}-${g.transition}`}>
              <div className="t">{`${g.domain}: ${g.transition.split('->').map((x) => RING[x] || x).join(' ← ')}`}</div>
              <div className="m">
                افت {fa(g.gap * 100)}٪ ({fa(g.from_value)} → {fa(g.to_value)}) · بازه {fa(g.ci[0] * 100)}–{fa(g.ci[1] * 100)}٪ ·
                سطح شواهد {fa(g.evidence_tier)}
              </div>
            </div>
          ))
      ) : (
        <Empty text="شکاف ≥ ۱۰٪ میان حلقه‌های سنجیده‌شده نیست." />
      )}
    </>
  );
}

function DiagnosisTab({ card }: { card: Card }) {
  const diagnoses = card.diagnoses || [];
  const cards = card.decision_cards || [];
  if (!diagnoses.length) {
    return <Empty text="تشخیصی ساخته نشد. موتور تشخیص را فقط از گلوگاه‌های معتبر زنجیره می‌سازد." />;
  }
  return (
    <>
      <h3>گلوگاه‌ها و اولویت</h3>
      {diagnoses.map((d) => (
        <div className="item" key={d.diagnosis_id}>
          <div className="t">
            {d.diagnosis_id} · {d.domain_fa}{' '}
            <span className={`tier ${d.evidence_level >= 3 ? 't2' : d.evidence_level >= 2 ? 't1' : 't0'}`}>
              شواهد {fa(d.evidence_level)}
            </span>{' '}
            <span className="st">{QUEUE_FA[d.queue] || d.queue}</span>
          </div>
          <div className="m">
            گذار {d.chain_break_fa} · افت {fa(d.severity * 100)}٪
            {d.gap_ci ? ` (${fa(d.gap_ci[0] * 100)}–${fa(d.gap_ci[1] * 100)}٪)` : ''} · حکم{' '}
            {VERDICT_FA[d.verdict] || d.verdict}
            <br />
            P {fa(d.priority.P, 2)} · P_eq {fa(d.priority.P_eq, 2)}
            {d.population_affected_share != null ? ` · جمعیت متأثر ${fa(d.population_affected_share * 100)}٪` : ''} ·
            شواهد لازم برای هزینه: سطح {fa(d.evidence_required)}
            <br />
            وضعیت: {d.action_mode === 'pilot' ? 'پایلوت مجاز' : 'اول ممیزی میدانی'}
            {d.equity.length ? ` · گروه محروم: ${d.equity.map((u) => `${u.group}:${u.disadvantaged} (${fa(u.eg)})`).join('، ')}` : ''}
          </div>
          {d.filters.map((f) => (
            <div className={`rule ${f.action === 'block' ? '' : 'rv'}`} key={f.rule_id}>
              قاعدهٔ {f.rule_id}: {f.reason_fa}
            </div>
          ))}
          <ul>
            {d.hypotheses.slice(0, 3).map((h) => (
              <li key={h.id}>{h.text_fa}</li>
            ))}
          </ul>
        </div>
      ))}

      <h3>کارت‌های تجویز</h3>
      {cards.length ? (
        cards.map((dc) => (
          <div className="item" key={dc.diagnosis_id}>
            <div className="t">
              {dc['2_address'].domain} — {dc['9_intervention'].family_fa}{' '}
              <span className="st">{QUEUE_FA[dc['9_intervention'].queue] || dc['9_intervention'].queue}</span>
            </div>
            <div className="m">{dc['1_problem']}</div>
            <div className="m">
              شدت: {fa(dc['4_severity'].gap * 100)}٪
              {dc['4_severity'].ci ? ` (${fa(dc['4_severity'].ci[0] * 100)}–${fa(dc['4_severity'].ci[1] * 100)}٪)` : ''}
              {dc['5_population_affected'] != null ? ` · جمعیت متأثر ${fa(dc['5_population_affected'] * 100)}٪` : ''}
              <br />
              شواهد: سطح {fa(dc['7_evidence_level'].level)} · لازم: {fa(dc['7_evidence_level'].required_for_cost)} —{' '}
              {dc['7_evidence_level'].reason_fa}
              <br />
              مداخله: {dc['9_intervention'].examples.join('، ')} · هزینه {dc['9_intervention'].cost_band} · برگشت‌پذیری{' '}
              {dc['9_intervention'].reversibility}
              <br />
              شیوه: {dc['9_intervention'].mode_fa}
              <br />
              طرح آزمون: {dc['10_test_design'].design} · {dc['10_test_design'].baseline_weeks} هفته پایه ·{' '}
              {dc['10_test_design'].comparison}
              <br />
              مالک: {dc['12_owner_and_time'].owners.join('، ')} · بازبینی {dc['12_owner_and_time'].review_date}
            </div>
            {dc['11_stop_rules'].length > 0 && (
              <>
                <b className="bandtag">قواعد توقف</b>
                <ul>
                  {dc['11_stop_rules'].map((rule) => (
                    <li key={rule}>{rule}</li>
                  ))}
                </ul>
              </>
            )}
            <div className="bandtag">{dc.tone_rule_fa}</div>
          </div>
        ))
      ) : (
        <Empty text="کارت تجویزی ساخته نشد." />
      )}
    </>
  );
}

function EquityTab({ card }: { card: Card }) {
  const equity = card.equity;
  if (!equity) return <Empty text="گزارش عدالت در این کارت نیست (سطح دسترسی یا داده ناکافی)." />;
  const refs = Object.entries(equity.by_ref || {});
  return (
    <>
      <div className="summary">{equity.rule_fa}</div>
      <h3>حکم‌های نابرابری</h3>
      {equity.unequal?.length ? (
        equity.unequal.map((u) => (
          <div className="item" key={`${u.ref}-${u.group}-${u.disadvantaged}`}>
            <div className="t">
              {u.ref} · گروه {u.group} — EG {fa(u.eg)}{' '}
              <span className="st" style={{ color: '#b03a3e' }}>
                نابرابر
              </span>
            </div>
            <div className="m">گروه محروم: {u.disadvantaged}</div>
          </div>
        ))
      ) : (
        <Empty text="حکم «نابرابر» صادر نشد؛ شرط‌های اختلاف، n و بازه برقرار نیست." />
      )}

      {refs.map(([ref, groups]) => (
        <div className="item" key={ref}>
          <div className="t">{ref}</div>
          {Object.entries(groups).map(([group, g]) =>
            group === 'spatial' ? (
              <div className="m" key={group}>
                فضایی: EG بالا/پایین ۲۰٪ = {fa(g.eg_top20_bottom20)} · سهم جمعیت زیر ۴۰: {fa((g.pop_share_below_40 ?? 0) * 100)}٪ ·{' '}
                {fa(g.hexes)} هگز · {VERDICT_FA[g.verdict || ''] || g.verdict} — {g.note_fa}
              </div>
            ) : (
              <div className="m" key={group}>
                گروه {group}: {VERDICT_FA[g.verdict || ''] || g.verdict}
                {g.eg != null ? ` · EG ${fa(g.eg)}` : ''}
                {g.groups
                  ? ` · ${Object.entries(g.groups)
                      .map(([label, v]) => `${label}: ${fa(v.std)} (n=${fa(v.n)})`)
                      .join('، ')}`
                  : ''}
              </div>
            ),
          )}
        </div>
      ))}
      {refs.length === 0 && <Empty text="گروه‌بندی قابل مقایسه‌ای وجود ندارد؛ پیمایش یا سرشماری بلوکی لازم است." />}
    </>
  );
}

function MonitorTab({ card }: { card: Card }) {
  const sens = card.boundary_sensitivity;
  return (
    <>
      <h3>پایداری نسبت به مرز</h3>
      {sens ? (
        <>
          <div className="summary">{sens.message_fa}</div>
          <div className="bandtag">
            سناریوها: مرز محدود {fa(sens.scenarios_m.restricted)} متر · مرز گسترده {fa(sens.scenarios_m.extended)} متر ·
            آستانهٔ حساسیت {fa(sens.threshold)} امتیاز
          </div>
          <table>
            <thead>
              <tr>
                <th>شاخص</th>
                <th>پایه</th>
                <th>محدود</th>
                <th>گسترده</th>
                <th>بیشترین تغییر</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(sens.by_indicator)
                .filter(([, v]) => v.sensitive)
                .map(([key, v]) => (
                  <tr key={key}>
                    <td>
                      {key}
                      <br />
                      <span className="st">حساس</span>
                    </td>
                    <td>{fa(v.base)}</td>
                    <td>{fa(v.restricted)}</td>
                    <td>{fa(v.extended)}</td>
                    <td>{fa(v.max_delta)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
          {!sens.sensitive.length && <Empty text="هیچ شاخصی بیش از آستانه به مرز حساس نیست." />}
          {sens.errors && Object.keys(sens.errors).length > 0 && (
            <div className="warn">سناریوهای ناموفق: {Object.entries(sens.errors).map(([k, v]) => `${k}: ${v}`).join(' · ')}</div>
          )}
        </>
      ) : (
        <Empty text="تحلیل حساسیت ساخته نشد (دادهٔ کافی یا مرزی برای بافر نبود)." />
      )}

      <h3>تناقض‌های گراف شواهد</h3>
      {card.conflicts?.length ? (
        card.conflicts.map((c) => (
          <div className="item" key={`${c.from}-${c.to}`}>
            <div className="m">
              {c.from} ⟂ {c.to} — {c.reason}
            </div>
          </div>
        ))
      ) : (
        <Empty text="تناقضی ثبت نشده است." />
      )}

      <h3>مرز مرجع و پایداری</h3>
      <div className="kv">
        <span>وضعیت مرز مرجع</span>
        <span>{card.reference_bounds_status || '—'}</span>
        <span>هشدارهای چارچوب</span>
        <span>{card.hood?.frame_warnings?.join('، ') || '—'}</span>
        <span>نسخهٔ خط لوله</span>
        <span dir="ltr">{card.pipeline_version}</span>
      </div>
      <p className="hint">
        مقایسهٔ دو دوره فقط وقتی ممکن است که برای همان محله دو تحلیل با دورهٔ متفاوت ذخیره شده باشد. در آن حالت موتور
        تغییر معنادار را می‌دهد.
      </p>
    </>
  );
}

function DataTab({ card }: { card: Card }) {
  const gaps = card.data_gaps || [];
  if (!gaps.length) return <Empty text="همهٔ شاخص‌ها محاسبه شده‌اند؛ شکاف داده‌ای نیست." />;
  return (
    <>
      <p className="hint">این شاخص‌ها بدون عدد گزارش شده‌اند. برای ارتقا، دادهٔ ورودی یا سنجش میدانی لازم است.</p>
      <table>
        <thead>
          <tr>
            <th>شاخص</th>
            <th>وضعیت</th>
            <th>نیاز</th>
          </tr>
        </thead>
        <tbody>
          {gaps.map((gap) => (
            <tr key={gap.indicator_id}>
              <td>
                {gap.name_fa}
                <br />
                <span className="bandtag" dir="ltr">
                  {gap.indicator_id}
                </span>
              </td>
              <td>
                <span className="st">{STATUS_FA[gap.status] || gap.status}</span>
                <br />
                <span className="bandtag">{gap.reason ? REASON_FA[gap.reason] || gap.reason : '—'}</span>
              </td>
              <td>
                {gap.needs.map((need) => (
                  <div className="bandtag" key={`${gap.indicator_id}-${need.connector}`}>
                    {need.need_fa}
                    {need.upload_kind ? ` · نوع بارگذاری: ${UPLOAD_KIND_FA[need.upload_kind as UploadKind] || need.upload_kind}` : ''}
                  </div>
                ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function ProvTab({ card }: { card: Card }) {
  const computed = (card.indicators || []).filter((row) => row.status === 'computed');
  const withProv = computed.filter((row) => row.provenance);
  return (
    <>
      <div className="summary">
        تحلیل {card.analysis_id} · خط لوله {card.pipeline_version} · بسته {card.package_version} · ساخته‌شده{' '}
        {faDate(card.generated_at)} · شاخص محاسبه‌شده {fa(computed.length)} از {fa((card.indicators || []).length)} · با
        شجرنامه {fa(withProv.length)}
      </div>

      <h3>منابع داده</h3>
      {sourceEntries(card.sources).map(([key, value]) => (
        <div className="item" key={key}>
          <div className="t">
            {SOURCE_FA[key] || key}{' '}
            <span className="st" style={{ color: value.ok ? '#0e7a5c' : '#b03a3e' }}>
              {value.ok ? 'دریافت شد' : 'خطا'}
            </span>
          </div>
          <div className="m">
            {value.retrieved_at ? faDate(value.retrieved_at) : 'زمان نامشخص'}
            {value.flags?.length ? ` · پرچم: ${value.flags.join('، ')}` : ''}
            {value.error ? ` · ${value.error}` : ''}
          </div>
        </div>
      ))}

      <h3>شاخص‌های محاسبه‌شده</h3>
      <table>
        <thead>
          <tr>
            <th>شاخص</th>
            <th>مقدار</th>
            <th>سطح</th>
            <th>منبع</th>
            <th>نسخهٔ روش</th>
          </tr>
        </thead>
        <tbody>
          {computed.map((row) => (
            <tr key={row.indicator_id}>
              <td>
                {row.name_fa}
                <br />
                <span className="bandtag" dir="ltr">
                  {row.indicator_id}
                </span>
              </td>
              <td>
                {fa(row.value_standardized, 1)}
                {row.std_ci && row.std_ci[0] != null ? (
                  <>
                    <br />
                    <span className="bandtag">
                      {fa(row.std_ci[0])}–{fa(row.std_ci[1])}
                    </span>
                  </>
                ) : null}
              </td>
              <td>{fa(row.reliability_tier)}</td>
              <td>
                {row.source_flag_fa}
                {row.n != null ? ` (n=${fa(row.n)})` : ''}
              </td>
              <td>
                {row.provenance?.method_version || '—'}
                <br />
                <span className="bandtag">{row.provenance?.retrieved_at ? faDate(row.provenance.retrieved_at) : '—'}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {computed.length === 0 && <Empty text="هیچ شاخصی با دادهٔ فعلی محاسبه نشد." />}
    </>
  );
}
