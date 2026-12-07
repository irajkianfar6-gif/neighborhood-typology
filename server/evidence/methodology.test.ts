/**
 * تست‌های ضدرگرسیون روش‌شناختی (ARA-NB-3.0)
 * هر تست یک قاعدهٔ صداقت را قفل می‌کند تا در فشار «کارت را منتشر کن» نشکند.
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { mergeDocumentedValues } from './merge';
import { MIN_REFERENCE_N, scoreValue } from './normalize';
import { computeReliability, spatialFit } from './reliability';
import type { DocumentedValue, ScoredValue } from './types';
import { assessOsmAdequacy } from '../neighborhood/osmAdequacy';
import { applyMapGates, DENSITY_CODES, POI_CODES } from '../neighborhood/indicators';
import { evaluateOpenCore } from './openCoreGate';
import { computeDqi } from './dqi';
import { classify3x3 } from '../openCore/matrix';
import { openFillable } from '../../src/algorithm/indicatorAcquisition';
import type { OsmLayer } from '../neighborhood/osmLayers';
import type { GazetteerEntry } from '../neighborhood/gazetteer';

const now = new Date().toISOString();

function doc(over: Partial<DocumentedValue> = {}): DocumentedValue {
  return {
    code: 'P4', raw: 80, unit: '%', source: 'test', sourceIds: [], channel: 'open_auto', tier: 'open_measured',
    geographyLevel: 'neighborhood', observedAt: now, fetchedAt: now, method: 'test', methodQuality: 1,
    sampleAdequacy: 1, cadence: 'monthly', ...over,
  };
}

function scored(over: Partial<ScoredValue> = {}): ScoredValue {
  return {
    ...doc(), score: 60, scoringMethod: 'percentile', percentile: 60, reliability: 0.8,
    reliabilityParts: { T: 0.8, S: 1, F: 1, N: 1, C: 0.5 }, alternatives: [], conflict: false, ...over,
  };
}

function entry(over: { isProxy?: boolean; areaKm2?: number } = {}): GazetteerEntry {
  return {
    neighborhoodId: 'test:1', nameFa: 'تست', nameAlt: [], cityFa: 'تهران', citySlug: 'tehran', provinceFa: 'تهران',
    centroid: { lat: 35.7, lng: 51.4 },
    boundary: {
      geojson: { type: 'Polygon', coordinates: [[[51.4, 35.7], [51.41, 35.7], [51.41, 35.71], [51.4, 35.7]]] },
      source: 'test', tier: over.isProxy ? 'derived' : 'official', version: 'v1', hash: 'h1',
      isProxy: Boolean(over.isProxy), areaKm2: over.areaKm2 ?? 1,
    },
    keys: ['تست'],
  };
}

function layer(points: number, category: OsmLayer['category'] = 'commerce'): OsmLayer {
  return {
    category, bbox: [51.3, 35.6, 51.5, 35.8], fetchedAt: now, observedAt: now, endpoint: 'https://overpass-api.de/api/interpreter',
    points: Array.from({ length: points }, (_, i) => ({ lng: 51.4 + i * 1e-5, lat: 35.7, kind: 'shop' })), areas: [],
  };
}

test('۱) نقشهٔ ناکافی: POI به missing تبدیل می‌شود، نه صفر', () => {
  const adequacy = assessOsmAdequacy({ areaKm2: 1, layers: { commerce: layer(2) }, network: { totalKm: 0.1, largestComponentKm: 0.1 } });
  assert.equal(adequacy.passed, false);
  const gated = applyMapGates(entry(), [doc({ code: 'P4', raw: 0 })], adequacy);
  const p4 = gated[0];
  assert.equal(p4.raw, null, 'صفر نگاشته‌نشده نباید صفر خدمت شود');
  assert.match(p4.missingReason ?? '', /MAPPING_INCOMPLETE/);
});

test('۱ب) نقشهٔ کافی: مقدار دست‌نخورده می‌ماند', () => {
  const adequacy = assessOsmAdequacy({ areaKm2: 1, layers: { commerce: layer(60) }, network: { totalKm: 12, largestComponentKm: 11 } });
  assert.equal(adequacy.passed, true);
  const gated = applyMapGates(entry(), [doc({ code: 'P4', raw: 72 })], adequacy);
  assert.equal(gated[0].raw, 72);
});

test('۲) مرز مشتق: شاخص سرانه/تراکم رد می‌شود', () => {
  const adequacy = assessOsmAdequacy({ areaKm2: 0.79, layers: { commerce: layer(60) }, network: { totalKm: 12, largestComponentKm: 11 } });
  const densityCode = [...DENSITY_CODES][0];
  const gated = applyMapGates(entry({ isProxy: true }), [doc({ code: densityCode, raw: 5 })], adequacy);
  assert.equal(gated[0].raw, null);
  assert.match(gated[0].missingReason ?? '', /PROXY_BOUNDARY/);
});

test('۳) کانال باز حق پرکردن شاخص پیمایشی را ندارد', () => {
  assert.equal(openFillable('S1'), false);
  assert.equal(openFillable('P4'), true);
  const merged = mergeDocumentedValues([doc({ code: 'S1', raw: 70 }), doc({ code: 'P4', raw: 70 })], 'tehran');
  assert.equal(merged.has('S1'), false, 'S1 فقط از پیمایش/ممیز/قرارداد');
  assert.equal(merged.has('P4'), true);
});

test('۴) دادهٔ استانی و ملی وارد امتیاز نمی‌شود', () => {
  const merged = mergeDocumentedValues([
    doc({ code: 'H1', raw: 60, channel: 'contract', tier: 'official', geographyLevel: 'province' }),
    doc({ code: 'H1', raw: 61, channel: 'contract', tier: 'official', geographyLevel: 'national' }),
  ], 'tehran');
  assert.equal(merged.size, 0);
});

test('۵) تناسب مکانی: مدل درشت‌تر از مرز، اعتماد صفر می‌گیرد', () => {
  assert.equal(spatialFit(11_000, 0.8), 0);
  assert.equal(spatialFit(10, 0.8), 1);
  const coarse = computeReliability(doc({ code: 'N3', geographyLevel: 'city', resolutionM: 11_000, areaKm2: 0.8, tier: 'open_model' }));
  assert.equal(coarse.reliability, 0);
  assert.equal(coarse.parts.S, 0);
});

test('۶) توزیع مرجع کم‌نمونه: امتیاز صدکی صادر نمی‌شود', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ara-ref-'));
  const values = Array.from({ length: MIN_REFERENCE_N - 5 }, (_, i) => 10 + i);
  fs.writeFileSync(path.join(dir, 'reference_distribution_testville.json'), JSON.stringify({
    version: 'ref-test', citySlug: 'testville', cityFa: 'شهر تست', builtAt: now, neighborhoods: values.length,
    indicators: { C2: { n: values.length, values, unit: 'count', lowerIsBetter: false } },
  }));
  const prev = process.env.ARA_REFERENCE_DIR;
  process.env.ARA_REFERENCE_DIR = dir;
  try {
    const r = scoreValue(doc({ code: 'C2', raw: 20, unit: 'count' }), 'testville');
    assert.equal(r.score, null);
    assert.equal(r.reason, 'REFERENCE_TOO_SMALL');
  } finally {
    if (prev === undefined) delete process.env.ARA_REFERENCE_DIR; else process.env.ARA_REFERENCE_DIR = prev;
  }
});

test('۷) دروازهٔ OPEN-CORE: مرز مشتق رد می‌شود و ادعای سرمایه نمی‌سازد', () => {
  const values = new Map<string, ScoredValue>([
    ['P2', scored({ code: 'P2' })], ['P4', scored({ code: 'P4' })], ['P5', scored({ code: 'P5' })],
    ['R1', scored({ code: 'R1' })], ['N2', scored({ code: 'N2' })], ['N4', scored({ code: 'N4' })],
  ]);
  const adequacy = assessOsmAdequacy({ areaKm2: 1, layers: { commerce: layer(60) }, network: { totalKm: 12, largestComponentKm: 11 } });
  const ok = evaluateOpenCore({ values, boundaryTier: 'official', osmAdequacy: adequacy, dqi: 0.8 });
  assert.equal(ok.level, 'OPEN_CORE');
  assert.equal(ok.axes.access.length, 4);

  const derived = evaluateOpenCore({ values, boundaryTier: 'derived', osmAdequacy: adequacy, dqi: 0.8 });
  assert.equal(derived.level, 'INSUFFICIENT');
  assert.match(derived.reasons.join(' '), /مرز مشتق/);
});

test('۸) ماتریس ۳×۳ با محورهای ناکافی طبقه‌بندی نمی‌کند', () => {
  const empty = classify3x3(new Map(), 'ref-test');
  assert.equal(empty.state, null);
  assert.equal(empty.accessLevel, null);
  const full = new Map<string, ScoredValue>([
    ['P2', scored({ code: 'P2', percentile: 80, score: 80 })], ['P4', scored({ code: 'P4', percentile: 70, score: 70 })],
    ['P5', scored({ code: 'P5', percentile: 60, score: 60 })], ['R1', scored({ code: 'R1', percentile: 50, score: 50 })],
    ['E2', scored({ code: 'E2', percentile: 20, score: 20 })], ['R2', scored({ code: 'R2', percentile: 25, score: 25 })],
  ]);
  const m = classify3x3(full, 'ref-test');
  assert.equal(m.accessLevel, 'mid');
  assert.equal(m.activityLevel, 'low');
  assert.ok(m.state?.startsWith('A'));
});

test('۹) کیفیت داده با تناسب مکانی صفر، قابل رتبه‌بندی نیست', () => {
  const values = new Map<string, ScoredValue>([['N3', scored({ code: 'N3', geographyLevel: 'city', resolutionM: 11_000, areaKm2: 0.8 })]]);
  const adequacy = assessOsmAdequacy({ areaKm2: 0.8, layers: { commerce: layer(1) }, network: { totalKm: 0, largestComponentKm: 0 } });
  const dqi = computeDqi(values, adequacy);
  assert.equal(dqi.rankable, false);
  assert.equal(dqi.band, 'not_rankable');
  assert.equal(dqi.adequacyPassed, false);
});

test('۱۰) هر شاخص POI در فهرست گیت هست و کد ناشناخته مسیر باز ندارد', () => {
  for (const code of ['P4', 'P5', 'N1', 'N2', 'R2', 'R3', 'C1', 'E2', 'R5']) assert.ok(POI_CODES.has(code));
  assert.equal(openFillable('ZZ'), false);
});
