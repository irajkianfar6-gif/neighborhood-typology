/**
 * مسیر گردآوری هر یک از ۴۰ شاخص + سطح انتشاری که این شاخص به‌تنهایی مجاز می‌کند.
 *
 * چرا جدا از ALGORITHM_INDICATORS: کاتالوگ شاخص‌ها متن روش‌شناسی است و نباید با
 * جزئیات کانال شلوغ شود؛ ولی قاعدهٔ «کانال باز حق پرکردن شاخص غیرباز را ندارد»
 * باید یک منبع صریح و قابل‌آزمون داشته باشد. هر کد شاخص دقیقاً یک ردیف اینجاست.
 */
export type AcquisitionPath = 'open_internet' | 'open_proxy' | 'contract_only' | 'survey_only' | 'field_only';
export type OpenCoreAxis = 'access' | 'environment' | 'activity';

export interface AcquisitionSpec {
  path: AcquisitionPath;
  /** حداکثر سطح انتشاری که مقدارِ این شاخص به‌تنهایی پشتیبانی می‌کند */
  maxLevelFromOpen: 'OPEN_CORE' | 'PROVISIONAL' | 'PUBLISHABLE';
  /** محور ماتریس ۳×۳ هستهٔ باز؛ null = در ماتریس باز شرکت نمی‌کند */
  openCoreAxis: OpenCoreAxis | null;
}

const S = (path: AcquisitionPath, maxLevelFromOpen: AcquisitionSpec['maxLevelFromOpen'] = 'OPEN_CORE', openCoreAxis: OpenCoreAxis | null = null): AcquisitionSpec =>
  ({ path, maxLevelFromOpen, openCoreAxis });

export const INDICATOR_ACQUISITION: Record<string, AcquisitionSpec> = {
  // سرمایهٔ انسانی — هیچ مسیر باز اینترنتی ندارد
  H1: S('contract_only'), H2: S('survey_only'), H3: S('contract_only'), H4: S('survey_only'), H5: S('contract_only'),
  // سرمایهٔ اجتماعی — همه پیمایشی
  S1: S('survey_only'), S2: S('survey_only'), S3: S('survey_only'), S4: S('survey_only'), S5: S('contract_only'),
  // اقتصادی — فقط E2 پروکسی باز دارد
  E1: S('contract_only'), E2: S('open_proxy', 'PROVISIONAL', 'activity'),
  E3: S('contract_only'), E4: S('contract_only'), E5: S('contract_only'),
  // کالبدی
  P1: S('contract_only'), P2: S('open_internet', 'PUBLISHABLE', 'access'), P3: S('field_only'),
  P4: S('open_internet', 'PUBLISHABLE', 'access'), P5: S('open_internet', 'PUBLISHABLE', 'access'),
  // طبیعی — کامل‌ترین سرمایه در مسیر باز
  N1: S('open_internet', 'PUBLISHABLE', 'access'), N2: S('open_internet', 'PUBLISHABLE', 'environment'),
  N3: S('open_internet', 'PROVISIONAL', 'environment'), N4: S('open_internet', 'PUBLISHABLE', 'environment'),
  N5: S('open_internet', 'PUBLISHABLE', 'environment'),
  // فرهنگی — فقط C1 پروکسی باز
  C1: S('open_proxy', 'PROVISIONAL', 'activity'),
  C2: S('contract_only'), C3: S('survey_only'), C4: S('survey_only'), C5: S('survey_only'),
  // نهادی — همه قرارداد/اسناد/خبرگان
  G1: S('contract_only'), G2: S('contract_only'), G3: S('survey_only'), G4: S('contract_only'), G5: S('contract_only'),
  // شبکه‌ای
  R1: S('open_internet', 'PUBLISHABLE', 'access'), R2: S('open_internet', 'PROVISIONAL', 'activity'),
  R3: S('open_internet', 'PUBLISHABLE', 'access'), R4: S('contract_only'), R5: S('open_internet', 'PROVISIONAL', 'activity'),
};

export function acquisitionOf(code: string): AcquisitionSpec | null {
  return INDICATOR_ACQUISITION[code] ?? null;
}

/** آیا این شاخص از کانال باز (OSM، ماهواره، دادهٔ باز خودکار) قابل پرکردن است؟ */
export function openFillable(code: string): boolean {
  const spec = acquisitionOf(code);
  return Boolean(spec && (spec.path === 'open_internet' || spec.path === 'open_proxy'));
}

/** کدهای شرکت‌کننده در محورهای ماتریس ۳×۳ هستهٔ باز */
export function openCoreAxisCodes(axis: OpenCoreAxis): string[] {
  return Object.entries(INDICATOR_ACQUISITION).filter(([, s]) => s.openCoreAxis === axis).map(([code]) => code);
}

/** کدهایی که در حالت باز هرگز مقدار نمی‌گیرند — برای فهرست «چه چیزی مشاهده‌ناپذیر است» */
export function notObservableFromOpen(): string[] {
  return Object.entries(INDICATOR_ACQUISITION).filter(([, s]) => s.path === 'survey_only' || s.path === 'field_only').map(([code]) => code);
}
