/**
 * دروازهٔ OPEN-CORE — محصول مستقل «فقط دادهٔ باز اینترنتی».
 *
 * چرا جدا از publicationGate: در حالت اینترنتی حداکثر ۱۴ شاخص از ۴۰ قابل محاسبه است و
 * سه سرمایه (S، G و عملاً C) هیچ مسیر بازی ندارند. دروازهٔ کارت کامل هرگز عبور نمی‌کند و
 * نتیجهٔ همیشگی INSUFFICIENT است. نرم‌کردن آن دروازه (کاهش آستانه‌ها) خطای روش‌شناختی است؛
 * راه درست، محصولی جداگانه با ادعای کمتر و دروازهٔ خودش است: پروفایل دسترسی و محیط،
 * بدون هیچ ادعایی دربارهٔ سرمایهٔ اجتماعی، فرهنگی یا نهادی.
 *
 * OPEN_CORE   — مرز official یا osm_admin، کفایت نقشهٔ OSM تأییدشده،
 *               ≥۴ از ۶ شاخص دسترسی و ≥۲ از ۴ شاخص محیطی معتبر، DQI ≥ ۰٫۶۵
 * INSUFFICIENT — غیر از آن (با دلیل‌های صریح)
 */
import type { OsmAdequacy } from '../neighborhood/osmAdequacy';
import type { BoundaryTier } from '../neighborhood/gazetteer';
import type { ScoredValue } from './types';

export type OpenCoreLevel = 'OPEN_CORE' | 'INSUFFICIENT';

export const OPEN_CORE_ACCESS = ['P2', 'P4', 'P5', 'R1', 'R3', 'N1'] as const;
export const OPEN_CORE_ENV = ['N2', 'N4', 'N5', 'R5'] as const;
export const OPEN_CORE_ACTIVITY = ['E2', 'R2', 'C1'] as const;

export const OPEN_CORE_MIN_ACCESS = 4;
export const OPEN_CORE_MIN_ENV = 2;
export const OPEN_CORE_MIN_DQI = 0.65;
export const OPEN_CORE_RELIABLE = 0.6;

export interface OpenCoreGateInput {
  values: Map<string, ScoredValue>;
  boundaryTier: BoundaryTier;
  osmAdequacy: OsmAdequacy;
  dqi: number;
}

export interface OpenCoreGateResult {
  level: OpenCoreLevel;
  reasons: string[];
  usableCodes: string[];
  axes: { access: string[]; environment: string[]; activity: string[] };
}

export function evaluateOpenCore(input: OpenCoreGateInput): OpenCoreGateResult {
  const reasons: string[] = [];
  const ok = (code: string): boolean => {
    const v = input.values.get(code);
    return Boolean(v && v.score !== null && v.reliability >= OPEN_CORE_RELIABLE);
  };
  const access = OPEN_CORE_ACCESS.filter(ok);
  const environment = OPEN_CORE_ENV.filter(ok);
  const activity = OPEN_CORE_ACTIVITY.filter(ok);

  if (input.boundaryTier === 'derived') reasons.push('مرز مشتق (بافر نقطه‌ای) برای پروفایل باز پذیرفته نیست؛ مرز رسمی یا osm_admin لازم است');
  if (!input.osmAdequacy.passed) reasons.push(input.osmAdequacy.reason);
  if (access.length < OPEN_CORE_MIN_ACCESS) reasons.push(`شاخص دسترسی معتبر ${access.length} از ${OPEN_CORE_ACCESS.length} (حداقل ${OPEN_CORE_MIN_ACCESS})`);
  if (environment.length < OPEN_CORE_MIN_ENV) reasons.push(`شاخص محیطی معتبر ${environment.length} از ${OPEN_CORE_ENV.length} (حداقل ${OPEN_CORE_MIN_ENV})`);
  if (input.dqi < OPEN_CORE_MIN_DQI) reasons.push(`DQI ${input.dqi.toFixed(2)} کمتر از ${OPEN_CORE_MIN_DQI}`);

  return reasons.length
    ? { level: 'INSUFFICIENT', reasons, usableCodes: [], axes: { access, environment, activity } }
    : { level: 'OPEN_CORE', reasons: [], usableCodes: [...access, ...environment, ...activity], axes: { access, environment, activity } };
}
