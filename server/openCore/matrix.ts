/**
 * ماتریس ۳×۳ «دسترسی کالبدی × فعالیت مشاهده‌پذیر» — خروجی شناسه‌دار محصول OPEN-CORE.
 *
 * هر دو محور از دادهٔ باز اندازه‌گیری می‌شوند؛ هیچ لایهٔ هنجاری (عدالت، سرمایهٔ اجتماعی)
 * وارد نمی‌شود و هیچ حالتی ادعای سرمایهٔ اجتماعی/فرهنگی/نهادی نمی‌کند.
 * اگر محورها کافی نباشند، طبقه‌بندی ممکن نیست و نتیجه صریحاً اعلام می‌شود.
 */
import type { ScoredValue } from '../evidence/types';

export type Level3 = 'low' | 'mid' | 'high';

export interface Matrix3x3Result {
  accessLevel: Level3 | null;
  activityLevel: Level3 | null;
  state: string | null;
  label: string;
  interventionFamily: string;
  basis: { accessCodes: string[]; activityCodes: string[]; referenceVersion: string | null };
}

const STATES: Record<`${Level3}_${Level3}`, { label: string; family: string }> = {
  low_low: { label: 'کمبود هم‌زمان دسترسی و فعالیت', family: 'مداخلهٔ پایهٔ همه‌جانبه' },
  low_mid: { label: 'فعالیت موجود، دسترسی ناکافی', family: 'رفع گلوگاه زیرساخت' },
  low_high: { label: 'ظرفیت فعال با زیرساخت ضعیف', family: 'رفع گلوگاه زیرساخت برای فعالیت موجود' },
  mid_low: { label: 'دسترسی متوسط، رکود فعالیت', family: 'تحریک فعالیت و بازار محلی' },
  mid_mid: { label: 'وضعیت میانه', family: 'بهبود هدفمند بر اساس بدترین شاخص خام' },
  mid_high: { label: 'فعالیت بالا با دسترسی میانه', family: 'تثبیت و رفع گلوگاه نقطه‌ای' },
  high_low: { label: 'زیرساخت بدون بهره‌برداری', family: 'مسئلهٔ تقاضا و کاربری، نه ساخت' },
  high_mid: { label: 'زیرساخت خوب، فعالیت میانه', family: 'اتصال ظرفیت‌ها' },
  high_high: { label: 'پهنهٔ پیشران', family: 'الگوبرداری و حفاظت از وضع موجود' },
};

const ACCESS_CODES = ['P2', 'P4', 'P5', 'R1', 'R3', 'N1'];
const ACTIVITY_CODES = ['E2', 'R2', 'C1'];
const MIN_ACCESS = 4;
const MIN_ACTIVITY = 2;

const usable = (v: ScoredValue | undefined) => Boolean(v && v.score !== null && v.reliability >= 0.6);

/** مقدار ۰..۱۰۰ برای محور: میانگین صدک (و در نبود آن امتیاز) کدهای قابل‌استفاده */
export function axisValue(values: Map<string, ScoredValue>, codes: string[]): number | null {
  const parts = codes.map((c) => values.get(c)).filter((v): v is ScoredValue => usable(v)).map((v) => v.percentile ?? v.score);
  const nums = parts.filter((x): x is number => typeof x === 'number');
  return nums.length ? nums.reduce((a, b) => a + b, 0) / nums.length : null;
}

const toLevel = (v: number): Level3 => (v < 33 ? 'low' : v < 67 ? 'mid' : 'high');

export function classify3x3(values: Map<string, ScoredValue>, referenceVersion: string | null, accessCodes = ACCESS_CODES, activityCodes = ACTIVITY_CODES): Matrix3x3Result {
  const access = accessCodes.filter((c) => usable(values.get(c)));
  const activity = activityCodes.filter((c) => usable(values.get(c)));
  const basis = { accessCodes: access, activityCodes: activity, referenceVersion };
  const accessScore = axisValue(values, access);
  const activityScore = axisValue(values, activity);

  if (access.length < MIN_ACCESS || activity.length < MIN_ACTIVITY || accessScore === null || activityScore === null) {
    return { accessLevel: null, activityLevel: null, state: null, label: 'طبقه‌بندی ممکن نیست', interventionFamily: 'تکمیل داده', basis };
  }
  const a = toLevel(accessScore);
  const f = toLevel(activityScore);
  const key = `${a}_${f}` as keyof typeof STATES;
  return {
    accessLevel: a,
    activityLevel: f,
    state: `A${Object.keys(STATES).indexOf(key) + 1}`,
    label: STATES[key].label,
    interventionFamily: STATES[key].family,
    basis,
  };
}
