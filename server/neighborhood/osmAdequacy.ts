/**
 * کفایت نقشهٔ OSM درون مرز محله.
 *
 * مسئله: در محله‌ای که OSM آن ناقص است، «هیچ POI ثبت نشده» با «هیچ خدمتی وجود ندارد»
 * یکی گرفته می‌شد و صفر وارد توزیع مرجع می‌شد؛ یعنی صدک همهٔ محلات دیگر آلوده می‌شد.
 * این ماژول پیش از هر شاخص مبتنی بر POI می‌پرسد: آیا این محله در نقشه به‌قدر کافی
 * نگاشته شده است؟ اگر نه، شاخص باید missing شود، نه صفر.
 *
 * سنجه‌ها فقط از همان لایه‌هایی می‌آیند که در حال حاضر واکشی می‌شوند (بدون منبع جدید):
 *  - چگالی عارضهٔ نگاشته‌شده (POI همهٔ دسته‌ها ÷ مساحت محله)
 *  - چگالی طول شبکهٔ معابر (از همان گراف P2)
 *  - پیوستگی شبکه: بزرگ‌ترین مؤلفهٔ متصل ÷ کل طول (شبکهٔ گسسته = نگارش ناقص)
 *  - پوشش پهنهٔ ساخته‌شده (اختیاری، از WorldCover/N5 در صورت وجود)
 */
import type { LayerCategory, OsmLayer } from './osmLayers';

export interface OsmAdequacy {
  passed: boolean;
  /** تعداد عارضه‌های نگاشته‌شدهٔ OSM (POI همهٔ دسته‌ها) */
  mappedPoints: number;
  featuresPerKm2: number;
  roadKmPerKm2: number;
  largestComponentShare: number;
  /** سهم محدودهٔ ساخته‌شده که در OSM نگاشته شده (اختیاری؛ WorldCover) */
  builtUpCoverage: number | null;
  reason: string;
  observedAt: string | null;
}

export const OSM_ADEQUACY = {
  minFeaturesPerKm2: 8,
  minRoadKmPerKm2: 0.5,
  minLargestComponentShare: 0.7,
  minBuiltUpCoverage: 0.15,
} as const;

export interface OsmAdequacyInput {
  areaKm2: number;
  layers: Partial<Record<LayerCategory, OsmLayer | null>>;
  /** از گراف پیادهٔ P2؛ null اگر شبکه محاسبه نشده باشد */
  network: { totalKm: number; largestComponentKm: number } | null;
  builtUpFraction?: number | null;
}

export function assessOsmAdequacy(input: OsmAdequacyInput): OsmAdequacy {
  const area = Number.isFinite(input.areaKm2) && input.areaKm2 > 0 ? input.areaKm2 : 0;
  const layers = Object.values(input.layers).filter((l): l is OsmLayer => Boolean(l));
  const mappedPoints = layers.reduce((sum, l) => sum + l.points.length, 0);
  const observedAt = layers.map((l) => l.observedAt).filter((x): x is string => Boolean(x)).sort().at(-1) ?? null;
  const featuresPerKm2 = area > 0 ? mappedPoints / area : 0;
  const roadKmPerKm2 = area > 0 && input.network ? input.network.totalKm / area : 0;
  const largestComponentShare = input.network && input.network.totalKm > 0
    ? input.network.largestComponentKm / input.network.totalKm
    : 0;
  const builtUpCoverage = typeof input.builtUpFraction === 'number' && Number.isFinite(input.builtUpFraction)
    ? Math.max(0, Math.min(1, input.builtUpFraction))
    : null;

  const reasons: string[] = [];
  if (!layers.length) reasons.push('هیچ لایهٔ OSM شهری در دسترس نیست');
  if (featuresPerKm2 < OSM_ADEQUACY.minFeaturesPerKm2) {
    reasons.push(`چگالی عارضهٔ نگاشته‌شده ${featuresPerKm2.toFixed(1)} در km² کمتر از ${OSM_ADEQUACY.minFeaturesPerKm2}`);
  }
  if (roadKmPerKm2 < OSM_ADEQUACY.minRoadKmPerKm2) {
    reasons.push(`طول شبکهٔ معابر ${roadKmPerKm2.toFixed(2)} km در km² کمتر از ${OSM_ADEQUACY.minRoadKmPerKm2}`);
  }
  if (largestComponentShare < OSM_ADEQUACY.minLargestComponentShare) {
    reasons.push(`شبکهٔ پیاده گسسته است (بزرگ‌ترین مؤلفه ${(largestComponentShare * 100).toFixed(0)}٪)`);
  }
  if (builtUpCoverage !== null && builtUpCoverage < OSM_ADEQUACY.minBuiltUpCoverage) {
    reasons.push(`پوشش پهنهٔ ساخته‌شده ${(builtUpCoverage * 100).toFixed(0)}٪ کمتر از ${(OSM_ADEQUACY.minBuiltUpCoverage * 100).toFixed(0)}٪`);
  }

  return {
    passed: reasons.length === 0,
    mappedPoints,
    featuresPerKm2: Math.round(featuresPerKm2 * 100) / 100,
    roadKmPerKm2: Math.round(roadKmPerKm2 * 1000) / 1000,
    largestComponentShare: Math.round(largestComponentShare * 1000) / 1000,
    builtUpCoverage: builtUpCoverage === null ? null : Math.round(builtUpCoverage * 1000) / 1000,
    reason: reasons.length ? `MAPPING_INCOMPLETE — ${reasons.join('؛ ')}` : 'کفایت نقشهٔ OSM تأیید شد',
    observedAt,
  };
}
