/**
 * مسیر بازکالیبراسیون آستانه‌ها (تنها مسیر مجاز برای تغییر L/U).
 *
 * قاعده: هیچ‌کس `calibrated` یا آستانه‌ها را دستی در threshold_registry_v2.json عوض نمی‌کند.
 * آستانهٔ تازه فقط از یک فایل ورودی تأییدشده (صورت‌جلسهٔ کمیتهٔ روش‌شناسی + منبع استنادی)
 * و از طریق همین اسکریپت ساخته می‌شود؛ خروجی یک رجیستری نسخه‌دار تازه (v3) با اثر انگشت
 * جدول L/U است. اثر انگشت نسخه، مبنای مقایسهٔ pilot و دروازهٔ انتشار است.
 *
 *   tsx scripts/calibrate_thresholds.ts --input calibration.csv --out kernel/registries/threshold_registry_v3.json \
 *       --version TH-v2.2 --minutes REF-1404-07-12 [--approve]
 *
 * ورودی CSV: code,unit,critical,target,basis,committee_ref
 * بدون --approve، خروجی calibrated=false و وضعیت PROPOSED است (پیش‌نویس، غیرقابل انتشار).
 * حذف یا بازنویسی رجیستری فعلی انجام نمی‌شود؛ v3 باید صریحاً با نسخهٔ بعدی معرفی شود.
 */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const KROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..', 'kernel');
const REG = path.join(KROOT, 'registries');
const CURRENT = path.join(REG, 'threshold_registry_v2.json');

const args = process.argv.slice(2);
const opt = (name: string): string | undefined => {
  const i = args.indexOf('--' + name);
  return i >= 0 ? args[i + 1] : undefined;
};
const approve = args.includes('--approve');

function die(msg: string): never {
  console.error('CALIBRATION REFUSED: ' + msg);
  process.exit(1);
}

const input = opt('input');
const out = opt('out');
const version = opt('version');
const minutes = opt('minutes');
if (!input || !out || !version || !minutes) {
  die('استفاده: --input <csv> --out <registry.json> --version <TH-vX.Y> --minutes <شمارهٔ صورت‌جلسه> [--approve]');
}

const canon = (o: unknown) => JSON.stringify(sortKeys(o));
function sortKeys(o: any): any {
  if (Array.isArray(o)) return o.map(sortKeys);
  if (o && typeof o === 'object') {
    return Object.keys(o).sort().reduce((acc: Record<string, unknown>, k) => {
      acc[k] = sortKeys(o[k]);
      return acc;
    }, {});
  }
  return o;
}
const sha = (o: unknown) => 'sha256:' + crypto.createHash('sha256').update(canon(o), 'utf8').digest('hex');

const current = JSON.parse(fs.readFileSync(CURRENT, 'utf8'));
const known = new Set(Object.keys(current.normative ?? {}));
const rows = fs
  .readFileSync(input, 'utf8')
  .replace(/^\uFEFF/, '')
  .split(/\r?\n/)
  .filter((l) => l.trim() && !l.trim().startsWith('#'));

const header = rows.shift()!.split(',').map((h) => h.trim());
const need = ['code', 'unit', 'critical', 'target', 'basis', 'committee_ref'];
if (need.some((h) => !header.includes(h))) die('CSV باید ستون‌های ' + need.join(',') + ' را داشته باشد');

const normative: Record<string, unknown> = {};
for (const line of rows) {
  const cells = line.split(',').map((c) => c.trim());
  const rec: Record<string, string> = {};
  header.forEach((h, i) => (rec[h] = cells[i] ?? ''));
  for (const k of need) if (!rec[k]) die(`ردیف «${rec.code || line}» فیلد ${k} را ندارد`);
  if (!known.has(rec.code)) die(`کد ${rec.code} در رجیستری فعلی نیست (شاخص ناشناخته کالیبره نمی‌شود)`);
  const critical = Number(rec.critical);
  const target = Number(rec.target);
  if (!Number.isFinite(critical) || !Number.isFinite(target) || critical === target) {
    die(`آستانهٔ ${rec.code} نامعتبر است (critical/target عدد و ناهم‌سان لازم است)`);
  }
  normative[rec.code] = {
    unit: rec.unit,
    target,
    critical,
    basis: rec.basis,
    calibrated: approve,
    committee_ref: rec.committee_ref,
  };
}

const luSig = sha(
  Object.keys(normative).sort().reduce((acc: Record<string, unknown>, code) => {
    const s = normative[code] as { critical: number; target: number };
    acc[code] = { L: s.critical, U: s.target };
    return acc;
  }, {}),
);

const next = {
  version,
  supersedes: [current.version, ...(current.supersedes ?? [])],
  calibrated: approve,
  status: approve ? 'CALIBRATED_PENDING_PILOT_RERUN' : 'PROPOSED',
  normative,
  percentile: current.percentile,
  percent_scale_passthrough: current.percent_scale_passthrough,
  winsorize: current.winsorize,
  minReferenceN: current.minReferenceN,
  status_bands: current.status_bands,
  calibration: {
    produced_by: 'scripts/calibrate_thresholds.ts',
    source_file: path.basename(input),
    committee_minutes: minutes,
    approved: approve,
    threshold_normative_hash: luSig,
    created_at: new Date().toISOString(),
  },
  pilotCompatibility: current.pilotCompatibility,
  recalibration: {
    ...(current.recalibration ?? {}),
    status: approve ? 'DONE_PENDING_PILOT_RERUN' : 'IN_PROGRESS',
    last_proposal: version,
  },
};

if (fs.existsSync(out)) die('فایل خروجی از قبل هست؛ نسخهٔ جدید را با نام تازه بسازید (بازنویسی ممنوع)');
fs.writeFileSync(out, JSON.stringify(next, null, 2) + '\n', 'utf8');
console.log(JSON.stringify({ written: out, version, calibrated: next.calibrated, threshold_normative_hash: luSig }, null, 2));
if (!approve) console.log('پیش‌نویس ساخته شد (calibrated=false). برای تأیید، با --approve و شمارهٔ صورت‌جلسه اجرا کنید.');
