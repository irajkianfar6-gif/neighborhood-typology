/**
 * شاخص کیفیت داده (DQI) — جدا از امتیاز شاخص و بدون ضرب در آن.
 *
 * محله‌ای که داده‌اش ناقص است نباید محروم‌تر یا برخوردارتر دیده شود؛ فقط نباید
 * رتبه‌بندی شود. بنابراین DQI یک گزارش مستقل است: مقدار، باند، اجزا و فهرست
 * شاخص‌هایی که کیفیت را پایین می‌آورند.
 *
 *   q(شاخص) = سطح منبع × کیفیت روش × پوشش × تازگی × تناسب مکانی
 */
import { freshness, SPATIAL_SCORE, spatialFit, TIER_SCORE } from './reliability';
import type { ScoredValue } from './types';
import type { OsmAdequacy } from '../neighborhood/osmAdequacy';

export interface DqiReport {
  value: number;
  band: 'high' | 'usable' | 'screening_only' | 'not_rankable';
  components: { source: number; coverage: number; temporal: number; spatial: number };
  rankable: boolean;
  byIndicator: Array<{ code: string; q: number; weakest: keyof DqiReport['components'] }>;
  adequacyPassed: boolean;
}

export const DQI_BANDS = { high: 0.8, usable: 0.65, screening: 0.5 } as const;

const r3 = (x: number) => Math.round(x * 1000) / 1000;

export function computeDqi(values: Map<string, ScoredValue>, adequacy: OsmAdequacy): DqiReport {
  const rows = [...values.values()]
    .filter((v) => v.score !== null)
    .map((v) => {
      const source = TIER_SCORE[v.tier] * Math.max(0, Math.min(1, v.methodQuality));
      const declaredCoverage = (v.details as { coverageFraction?: number } | undefined)?.coverageFraction;
      const coverage = typeof declaredCoverage === 'number' ? declaredCoverage : adequacy.passed ? 1 : 0.5;
      const temporal = freshness(v);
      const spatial = SPATIAL_SCORE[v.geographyLevel] * spatialFit((v as { resolutionM?: number | null }).resolutionM ?? null, (v as { areaKm2?: number | null }).areaKm2 ?? null);
      const q = source * Math.max(0, Math.min(1, coverage)) * temporal * spatial;
      const parts = { source, coverage, temporal, spatial };
      const weakest = (Object.entries(parts) as Array<[keyof typeof parts, number]>).sort((a, b) => a[1] - b[1])[0][0];
      return { code: v.code, q, weakest, ...parts };
    });

  const mean = (pick: (r: (typeof rows)[number]) => number) => (rows.length ? rows.reduce((s, r) => s + pick(r), 0) / rows.length : 0);
  const value = mean((r) => r.q);
  const band = value >= DQI_BANDS.high ? 'high' : value >= DQI_BANDS.usable ? 'usable' : value >= DQI_BANDS.screening ? 'screening_only' : 'not_rankable';
  return {
    value: r3(value),
    band,
    components: { source: r3(mean((r) => r.source)), coverage: r3(mean((r) => r.coverage)), temporal: r3(mean((r) => r.temporal)), spatial: r3(mean((r) => r.spatial)) },
    rankable: value >= DQI_BANDS.screening,
    byIndicator: rows.map((r) => ({ code: r.code, q: r3(r.q), weakest: r.weakest })),
    adequacyPassed: adequacy.passed,
  };
}
