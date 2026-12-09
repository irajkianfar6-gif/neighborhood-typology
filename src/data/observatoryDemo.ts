// دادهٔ مرجع کارت رصدخانه محلات — برگرفته از کارت نمونهٔ نارمک (v0.7)
// این اعداد از پیش‌فرض‌های v0.7 آمده‌اند و تا اجرای تحلیل واقعی جایگزین نمی‌شوند.

export const OBS_DEMO_IDENTITY = {
  zone_id: 'target',
  name: 'نارمک',
  city: 'تهران',
  boundary_kind: 'osm_relation',
  area_km2: 2.61,
  population: 49240,
  n_cells: 109,
  zone_key: 'تهران|نارمک',
};

export type Cap = {
  name_fa: string;
  code: string;
  overall: { score: number | null; ci: [number, number] | null; band?: string; n: number };
  coverage: string;
};

export const OBS_DEMO_CAPITALS: Cap[] = [
  { name_fa: 'سرمایه انسانی', code: 'H', overall: { score: 58.5, ci: [53.2, 64.1], band: 'بین ضعیف و متوسط', n: 3 }, coverage: '3/5' },
  { name_fa: 'سرمایه اجتماعی', code: 'S', overall: { score: 59.2, ci: [52.2, 66.6], band: 'بین ضعیف و متوسط', n: 4 }, coverage: '4/5' },
  { name_fa: 'سرمایه اقتصادی', code: 'E', overall: { score: 44.2, ci: [39.6, 49.2], band: 'ضعیف', n: 5 }, coverage: '5/5' },
  { name_fa: 'سرمایه کالبدی', code: 'P', overall: { score: 49.0, ci: [46.1, 52.0], band: 'ضعیف', n: 5 }, coverage: '5/5' },
  { name_fa: 'سرمایه طبیعی', code: 'N', overall: { score: 46.2, ci: [41.9, 50.8], band: 'ضعیف', n: 5 }, coverage: '5/5' },
  { name_fa: 'سرمایه فرهنگی', code: 'C', overall: { score: 64.1, ci: [57.3, 71.2], band: 'بین ضعیف و متوسط', n: 3 }, coverage: '3/5' },
  { name_fa: 'سرمایه نهادی/حکمرانی', code: 'G', overall: { score: 51.9, ci: [46.9, 57.3], band: 'ضعیف', n: 5 }, coverage: '5/5' },
  { name_fa: 'سرمایه شبکه‌ای', code: 'R', overall: { score: 66.0, ci: [61.7, 69.9], band: 'متوسط', n: 4 }, coverage: '4/5' },
];

export const OBS_DEMO_DOMAINS = [
  {
    key: 'green',
    name_fa: 'فضای سبز و عمومی',
    rings: {
      C: { status: 'valid', score: 52.5 },
      A: { status: 'valid', score: 73.1 },
      U: { status: 'proxy', score: 18 },
      E: { status: 'hypothesis', score: 34 },
      O: { status: 'unmeasured', score: null },
    },
    gaps: [{ from: 'A', to: 'U', drop: 55.1, significant: true, validity: 'proxy' }],
  },
  {
    key: 'transit',
    name_fa: 'حمل‌ونقل',
    rings: {
      C: { status: 'no_data', score: null },
      A: { status: 'valid', score: 52.5 },
      U: { status: 'unmeasured', score: null },
      E: { status: 'no_data', score: null },
      O: { status: 'proxy', score: 95 },
    },
    gaps: [],
  },
  {
    key: 'education',
    name_fa: 'آموزش',
    rings: {
      C: { status: 'no_data', score: null },
      A: { status: 'valid', score: 72.2 },
      U: { status: 'unmeasured', score: null },
      E: { status: 'unmeasured', score: null },
      O: { status: 'unmeasured', score: null },
    },
    gaps: [],
  },
  {
    key: 'employment',
    name_fa: 'اشتغال و مهارت',
    rings: {
      C: { status: 'proxy', score: 40.3 },
      A: { status: 'proxy', score: 86.7 },
      U: { status: 'no_data', score: null },
      E: { status: 'unmeasured', score: null },
      O: { status: 'proxy', score: 56.5 },
    },
    gaps: [{ from: 'A', to: 'O', drop: 30.2, significant: true, validity: 'proxy' }],
  },
  {
    key: 'housing',
    name_fa: 'مسکن',
    rings: {
      C: { status: 'valid', score: 61.9 },
      A: { status: 'valid', score: 31 },
      U: { status: 'unmeasured', score: null },
      E: { status: 'unmeasured', score: null },
      O: { status: 'proxy', score: 40.8 },
    },
    gaps: [{ from: 'C', to: 'A', drop: 30.9, significant: true, validity: 'valid' }],
  },
  {
    key: 'health',
    name_fa: 'سلامت',
    rings: {
      C: { status: 'proxy', score: 61.7 },
      A: { status: 'no_data', score: null },
      U: { status: 'proxy', score: 55.4 },
      E: { status: 'unmeasured', score: null },
      O: { status: 'unmeasured', score: null },
    },
    gaps: [],
  },
  {
    key: 'safety',
    name_fa: 'امنیت و ایمنی',
    rings: {
      C: { status: 'valid', score: 57.2 },
      A: { status: 'proxy', score: 48.3 },
      U: { status: 'unmeasured', score: null },
      E: { status: 'proxy', score: 62.1 },
      O: { status: 'proxy', score: 54.8 },
    },
    gaps: [{ from: 'C', to: 'A', drop: 8.9, significant: false, validity: 'proxy' }],
  },
  {
    key: 'culture',
    name_fa: 'فرهنگ و اوقات فراغت',
    rings: {
      C: { status: 'valid', score: 66.4 },
      A: { status: 'valid', score: 58.7 },
      U: { status: 'hypothesis', score: 41 },
      E: { status: 'hypothesis', score: 39 },
      O: { status: 'unmeasured', score: null },
    },
    gaps: [{ from: 'C', to: 'U', drop: 25.4, significant: true, validity: 'valid' }],
  },
];

export const OBS_DEMO_KQTR = {
  K: { score: 54.5, ci: [51.8, 57.2] as [number, number], band: 'ضعیف', n: 13 },
  Q: { score: 53.2, ci: [50.8, 55.5] as [number, number], band: 'ضعیف', n: 21, label_fa: 'کامل · سنجیده‌شده در چهار حلقه' },
  T: { status: 'ok', T: 0.78, verdict: 'کمتر از انتظار با این سطح سرمایه', n_reference: 118 },
  R: { status: 'ok', trend_fa: 'ناپایدار' },
};

export const OBS_DEMO_BOTTLENECKS = [
  { name_fa: 'دسترسی پیاده به فضای سبز', score: 73.1, score_ci: [68.1, 78.1] as [number, number], band: 'متوسط', tier: 2, status: 'measured' },
  { name_fa: 'تجربهٔ پارک (نورپردازی و ایمنی)', score: 34, score_ci: [26, 42] as [number, number], band: 'بحرانی', tier: 1, status: 'hypothesis' },
  { name_fa: 'ظرفیت مسکن', score: 61.9, score_ci: [56.9, 66.9] as [number, number], band: 'متوسط', tier: 2, status: 'measured' },
  { name_fa: 'دسترسی مسکن', score: 31, score_ci: [25, 37] as [number, number], band: 'بحرانی', tier: 1, status: 'measured' },
  { name_fa: 'تراکم ایستگاه حمل‌ونقل', score: null, score_ci: null, band: 'بدون داده', tier: 0, status: 'unmeasured', drop: 55.1 },
  { name_fa: 'دسترسی مدرسه بدون گذر از شریان', score: 72.2, score_ci: [67.2, 77.2] as [number, number], band: 'متوسط', tier: 1, status: 'measured' },
];

export const OBS_DEMO_HYPOTHESES = [
  {
    pattern_fa: 'افت شدید از دسترسی به استفاده در فضای سبز',
    candidate_causes: ['کمبود روشنایی و ایمنی در ساعات شب', 'کیفیت پایین کفپوش و مبلمان', 'فاصلهٔ ادراکی بیشتر از فاصلهٔ واقعی'],
  },
  {
    pattern_fa: 'ظرفیت مسکن بالا در برابر دسترسی پایین',
    candidate_causes: ['قیمت اجاره بالاتر از توان خانوار', 'تمرکز واحدهای کوچک بدون سند'],
  },
  {
    pattern_fa: 'آموزش: دسترسی خوب اما پیامد اندازه‌گیری‌نشده',
    candidate_causes: ['نبود دادهٔ پیشرفت تحصیلی در سطح محله'],
  },
];

export const OBS_DEMO_PASSPORTS = [
  {
    intervention: 'بهبود روشنایی و ایمنی پارک محله',
    design: 'آزمایش پیش-پس با گروه مقایسه در دو پارک هم‌سطح',
    mde_score_units: 8.4,
    status: 'eligible',
    comparison_group: 'پارک محلهٔ مجاور با شرایط کالبدی مشابه',
    rules: [{ rule_id: 'R-07', action: 'warn', reason_fa: 'بدون دادهٔ تجربه، ارزیابی اثر فقط از پیمایش میدانی ممکن است' }],
    stop_rules: ['کاهش ۱۰٪ استفاده پس از سه ماه', 'شکایت ثبت‌شدهٔ ایمنی در دو ماه پیاپی'],
    intervention_id: 'iv_light_green',
  },
  {
    intervention: 'خط ایمن پیاده به مدرسه',
    design: 'طراحی مسیر با آرام‌سازی ترافیک و پایش تصادف',
    mde_score_units: 6.1,
    status: 'small_pilot_only',
    comparison_group: 'مدرسهٔ هم‌اندازه در محلهٔ همتا',
    rules: [{ rule_id: 'R-12', action: 'block', reason_fa: 'شواهد کافی برای مقیاس کامل نیست' }],
    stop_rules: ['افزایش تصادف در بازهٔ پایش'],
    intervention_id: 'iv_safe_school',
  },
  {
    intervention: 'تسهیل دسترسی به مسکن استیجاری',
    design: 'پایلوت مشاورهٔ اجاره و بانک واحدهای خالی',
    mde_score_units: 5.5,
    status: 'requires_review',
    comparison_group: 'خانوارهای هم‌درآمد در محلهٔ همتا',
    rules: [],
    stop_rules: ['نبود دادهٔ قیمت در دو دورهٔ پیاپی'],
    intervention_id: 'iv_housing',
  },
];

export const OBS_DEMO_PRIORITIES = [
  { rank: 1, indicator_id: 'cap.P3', P_eq: 0.82, rank_stability: 0.91, stable: true, queue: 'actionable' },
  { rank: 2, indicator_id: 'derived.green_access_400m', P_eq: 0.74, rank_stability: 0.86, stable: true, queue: 'actionable' },
  { rank: 3, indicator_id: 'cap.E4', P_eq: 0.69, rank_stability: 0.62, stable: false, queue: 'needs_authority' },
  { rank: 4, indicator_id: 'cap.H5', P_eq: 0.58, rank_stability: 0.55, stable: false, queue: 'needs_authority', hypothesis_only: true },
];

export const OBS_DEMO_EQUITY = {
  'derived.green_access_400m': {
    status: 'ok',
    EG: 12,
    unequal: false,
    group_low: { value: 68.4, ci: [62.1, 74.7] as [number, number] },
    group_high: { value: 71.8, ci: [66.2, 77.4] as [number, number] },
    note_fa: 'اختلاف کمتر از آستانهٔ ۱۵ امتیاز است.',
  },
  'derived.green_access_400m_elderly': {
    status: 'ok',
    EG: 19,
    unequal: true,
    group_low: { value: 59.2, ci: [52.0, 66.4] as [number, number] },
    group_high: { value: 78.1, ci: [71.1, 85.1] as [number, number] },
    note_fa: 'گروه سالمند دسترسی کمتر دارد؛ بازه‌ها جدا هستند.',
  },
  'derived.stop_density': { status: 'no_data' },
};

export const OBS_DEMO_COVERAGE = {
  peers: { status: 'ok', n: 12, match_quality: 'خوب', keys_used: ['جمعیت', 'تراکم', 'فاصله از مرکز'], caliper_met: true },
  monitoring: {
    status: 'ok',
    previous: { period: '۱۴۰۴' },
    n_significant: 2,
    alerts: [
      { severity: 'medium', text_fa: 'کاهش ۶ امتیازی در دسترسی سبز نسبت به تحلیل ۱۴۰۴ (بیشتر از کمینهٔ تغییر معنادار).' },
      { severity: 'info', text_fa: 'سه شاخص بدون داده در این دوره باقی مانده‌اند.' },
    ],
    changes: [
      { indicator_id: 'derived.green_access_400m', prev: 79.1, cur: 73.1, delta: -6, significant: true },
      { indicator_id: 'cap.P1', prev: 62.0, cur: 61.9, delta: -0.1, significant: false },
      { indicator_id: 'cap.E1', prev: 44.8, cur: 40.3, delta: -4.5, significant: true },
    ],
  },
  learning: {
    L_t: 0.34,
    V_t: 6.2,
    V_ref: 40,
    slower_than_change: false,
    n_need_correction: 1,
    capabilities: { S_sensing: 0.72, I_interpretation: 0.58, F_feedback: 0.41, A_adaptation: 0.35, M_memory: 0.29 },
    note_fa: 'یادگیری نهادی فقط از تصمیم‌های ثبت‌شده محاسبه می‌شود؛ سطح اتکا صفر است.',
  },
  d_t: { value: 3, alert: false },
};

export const OBS_DEMO_DATA_GAPS = [
  { indicator_id: 'cap.P3', name_fa: 'تجربهٔ فضای عمومی', status: 'unmeasured', reason: 'نیاز به پیمایش میدانی کوتاه (۱۵ پرسش)' },
  { indicator_id: 'cap.H3', name_fa: 'مهارت شغلی', status: 'insufficient_data', reason: 'نمونهٔ کمتر از حد کمینه در سطح محله' },
  { indicator_id: 'derived.transit_text', name_fa: 'کیفیت حمل‌ونقل از متن', status: 'pending', reason: 'استخراج متن منابع محلی اجرا نشده' },
  { indicator_id: 'cap.N3', name_fa: 'ریسک سیل', status: 'insufficient_data', reason: 'مدل ارتفاعی با تفکیک کافی موجود نیست' },
];

export const OBS_DEMO_PROVENANCE = {
  registry_version: '2026.12 · ۴۰ شاخص',
  sweep: { status: 'ok' },
  n_contradictions: 1,
  llm_calls: 2,
  spent: 0.42,
  warnings: ['یک شاخص پروکسی در حلقهٔ پیامد است؛ نتیجه نباید به‌عنوان اندازه‌گیری قطعی خوانده شود.'],
  contradictions: [{ from: 'derived.green_access_400m', to: 'cap.N1', reason: 'مساحت سبز بالا اما دسترسی کم — ناشی از پراکندگی لکه‌های کوچک' }],
};

export const OBS_DEMO_CRITIC = {
  verdict: 'not_run',
  reason: 'منتقد اجرا نشد؛ کلید مدل در این نشست تنظیم نشده است.',
};

export const OBS_DEMO_HISTORY = [
  { period: '۱۴۰۲', K: 47.9, Q: 48.1 },
  { period: '۱۴۰۳', K: 50.4, Q: 50.8 },
  { period: '۱۴۰۴', K: 52.8, Q: 51.9 },
  { period: '۱۴۰۵', K: 54.5, Q: 53.2 },
];

export const OBS_DEMO_PREFLIGHT = [
  { name: 'python_required', status: 'ok', detail: '۱۴ کتابخانه', affects: 'همه' },
  { name: 'worldpop', status: 'ok', detail: 'irn_ppp_2020_UNadj.tif (2210 MB)', affects: 'جمعیت' },
  { name: 'registry', status: 'ok', detail: '2026.12 · ۴۰ شاخص', affects: 'همه' },
  { name: 'database', status: 'ok', detail: 'postgres', affects: 'ماندگاری' },
  { name: 'overpass', status: 'ok', detail: 'HTTP 200', affects: 'شاخص‌های نقشه‌ای' },
  { name: 'ohsome', status: 'warn', detail: 'ConnectTimeout', affects: 'روند E2' },
  { name: 'rs_node', status: 'ok', detail: 'health=ok · امضا=ok', affects: 'N1، N3، N4' },
  { name: 'neshan', status: 'skip', detail: 'کلید تنظیم نشده', affects: 'کامل‌بودن POI' },
];

export const OBS_DEMO_THRESHOLDS = [
  { label: 'مرز باندهای امتیاز', value: '۳۹ / ۵۹ / ۷۴ / ۸۹', doc: '۳۹ / ۵۹ / ۷۴ / ۸۹', origin: 'سند مادر', changed: false },
  { label: 'آستانه شکاف عدالت فضایی (EG)', value: '۱۵', doc: '۱۵', origin: 'سند مادر', changed: false },
  { label: 'کمینه تغییر معنادار (امتیاز)', value: '۵', doc: '۵', origin: 'ابزار', changed: false },
  { label: 'آستانه HAND سیل‌خیزی (متر)', value: '۵', doc: '۵', origin: 'ادبیات', changed: false },
];

export const OBS_DEMO_USERS = [
  { username: 'admin', role: 'مدیر', last: '۱۴۰۵/۰۹/۱۸ ۱۰:۳۰', active: true },
  { username: 'ali', role: 'تحلیلگر', last: '۱۴۰۵/۰۹/۱۸ ۱۱:۰۲', active: true },
  { username: 'sara', role: 'ناظر', last: '—', active: false },
];

export const OBS_DEMO_AUDIT = [
  { ts: '۱۴۰۵/۰۹/۱۸ ۱۱:۰۲', user: 'ali', role: 'analyst', action: 'POST /v1/analyses', status: 202 },
  { ts: '۱۴۰۵/۰۹/۱۸ ۱۰:۴۱', user: 'sara', role: 'viewer', action: 'POST /v1/decisions', status: 403 },
  { ts: '۱۴۰۵/۰۹/۱۸ ۱۰:۳۰', user: 'admin', role: 'admin', action: 'POST /v1/users', status: 201 },
];

export const OBS_DEMO_BUNDLE = [
  { name: 'population.csv', indicators: ['جمعیت'], present: true },
  { name: 'green_areas.geojson', indicators: ['cap.N1', 'derived.green_access_400m'], present: true },
  { name: 'flood_points.geojson', indicators: ['cap.N3'], present: false },
  { name: 'expert_ratings.csv', indicators: ['باندها'], present: false },
  { name: 'raw_texts.jsonl', indicators: ['متن محلی'], present: true },
  { name: 'docs.jsonl', indicators: ['استخراج'], present: false },
];
