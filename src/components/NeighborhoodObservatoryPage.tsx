import { useRef, useState } from 'react';
import '../styles/observatory.css';
import ObservatoryMap, { type SelectedNeighborhood } from './observatory/ObservatoryMap';
import {
  OBS_DEMO_CAPITALS,
  OBS_DEMO_DOMAINS,
  OBS_DEMO_KQTR,
  OBS_DEMO_BOTTLENECKS,
  OBS_DEMO_HYPOTHESES,
  OBS_DEMO_PASSPORTS,
  OBS_DEMO_PRIORITIES,
  OBS_DEMO_EQUITY,
  OBS_DEMO_COVERAGE,
  OBS_DEMO_DATA_GAPS,
  OBS_DEMO_PROVENANCE,
  OBS_DEMO_CRITIC,
  OBS_DEMO_HISTORY,
  OBS_DEMO_PREFLIGHT,
  OBS_DEMO_THRESHOLDS,
  OBS_DEMO_USERS,
  OBS_DEMO_AUDIT,
  OBS_DEMO_BUNDLE,
} from '../data/observatoryDemo';

/* ------------------------------------------------------------------ ابزارها */
const FA = '۰۱۲۳۴۵۶۷۸۹';
const fa = (x: number | null | undefined, d = 0): string => {
  if (x == null || !Number.isFinite(x)) return '—';
  return x.toFixed(d).replace(/\d/g, (c) => FA[+c]).replace('.', '٫').replace('-', '−');
};

const RING: Record<string, string> = { C: 'ظرفیت', A: 'دسترسی', U: 'استفاده', E: 'تجربه', O: 'پیامد' };
const RING_KEYS = ['C', 'A', 'U', 'E', 'O'];
const STATUS: Record<string, string> = {
  valid: 'معتبر',
  proxy: 'پراکسی',
  hypothesis: 'فرضیه',
  unmeasured: 'اندازه‌گیری‌نشده',
  no_data: 'بدون داده',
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
const BOUNDARY_QUALITY_FA: Record<string, string> = {
  authoritative: 'مرز رسمی شهرداری',
  confirmed_osm: 'مرز تأییدشده OSM',
  provisional: 'مرز مشتق (پروکسی)',
  unknown: 'مرز نامشخص',
};
const TIER = ['t0', 't1', 't2'];
const DSTAT: Record<string, string> = {
  proposed: 'پیشنهادی',
  approved: 'تصویب‌شده',
  implemented: 'اجراشده',
  stopped: 'متوقف',
  completed: 'پایان‌یافته',
  rejected: 'ردشده',
};

/* --------------------------------------------------------- اجزای کوچک رابط */
function Track({ score, ci }: { score: number | null; ci: [number, number] | null }) {
  const clamp = (v: number) => Math.max(0, Math.min(100, v));
  return (
    <div className="track">
      {ci && (
        <span
          className="ci"
          style={{ right: `${clamp(ci[0])}%`, width: `${clamp(ci[1]) - clamp(ci[0])}%` }}
        />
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

function HistSvg({ rows }: { rows: Array<{ period: string; K: number; Q: number }> }) {
  const W = 400;
  const H = 120;
  const p = 22;
  const xs = (i: number) => W - p - (i * (W - 2 * p)) / Math.max(1, rows.length - 1);
  const ys = (v: number) => H - p - ((v - 30) / 50) * (H - 2 * p);
  const line = (key: 'K' | 'Q', color: string) => (
    <polyline
      fill="none"
      stroke={color}
      strokeWidth={2}
      points={rows.map((r, i) => `${xs(i)},${ys(r[key])}`).join(' ')}
    />
  );
  return (
    <>
      <svg className="hist" viewBox={`0 0 ${W} ${H}`}>
        <line x1={p} x2={W - p} y1={ys(40)} y2={ys(40)} stroke="#c9d1d7" strokeDasharray="3 3" />
        {line('K', '#1d5940')}
        {line('Q', '#c9a227')}
        {rows.map((r, i) => (
          <g key={r.period}>
            <circle cx={xs(i)} cy={ys(r.K)} r={3} fill="#1d5940">
              <title>{`K ${fa(r.K, 1)}`}</title>
            </circle>
            <circle cx={xs(i)} cy={ys(r.Q)} r={3} fill="#c9a227">
              <title>{`Q ${fa(r.Q, 1)}`}</title>
            </circle>
            <text x={xs(i)} y={H - 5} fontSize={9} textAnchor="middle" fill="#6b7a86">
              {r.period}
            </text>
          </g>
        ))}
      </svg>
      <div className="bandtag">خط سبز: K · خط برنز: Q · خط‌چین: مرز ۴۰</div>
    </>
  );
}

/* --------------------------------------------------------------- صفحه اصلی */
type Step = 1 | 2 | 3 | 4 | 5;
type Tab = 'summary' | 'chains' | 'gaps' | 'equity' | 'monitor' | 'data' | 'prov';
type AdminTab = 'preflight' | 'calib' | 'users' | 'audit';

export default function NeighborhoodObservatoryPage() {
  const [step, setStep] = useState<Step>(1);
  const [city, setCity] = useState('تهران');
  const [name, setName] = useState('نارمک');
  const [confirmed, setConfirmed] = useState(false);
  const [drawing, setDrawing] = useState(false);
  const [points, setPoints] = useState<Array<[number, number]>>([]);
  const [pickedBoundary, setPickedBoundary] = useState<SelectedNeighborhood | null>(null);
  const [view, setView] = useState<'technical' | 'public'>('technical');
  const [tab, setTab] = useState<Tab>('summary');
  const [adminTab, setAdminTab] = useState<AdminTab>('preflight');
  const [period, setPeriod] = useState('۱۴۰۵');
  const [satellite, setSatellite] = useState(true);
  const [budget, setBudget] = useState(3);
  const [progress, setProgress] = useState<number | null>(null);
  const timer = useRef<number | null>(null);

  const tabs: Array<{ id: Tab; label: string; tech?: boolean }> = [
    { id: 'summary', label: 'خلاصه' },
    { id: 'chains', label: 'زنجیره‌ها' },
    { id: 'gaps', label: 'گلوگاه و اقدام' },
    { id: 'equity', label: 'عدالت و همتا', tech: true },
    { id: 'monitor', label: 'پایش و یادگیری' },
    { id: 'data', label: 'شکاف داده' },
    { id: 'prov', label: 'شجره‌نامه', tech: true },
  ];

  const startRun = () => {
    if (timer.current) window.clearInterval(timer.current);
    setProgress(4);
    timer.current = window.setInterval(() => {
      setProgress((p) => {
        const next = (p ?? 0) + Math.random() * 14 + 6;
        if (next >= 100) {
          if (timer.current) window.clearInterval(timer.current);
          window.setTimeout(() => {
            setProgress(null);
            setStep(4);
          }, 400);
          return 100;
        }
        return next;
      });
    }, 320);
  };

  const go = (s: Step) => setStep(s);
  const visibleTabs = tabs.filter((t) => !(view === 'public' && t.tech));

  return (
    <div className="nvo">
      <header className="top">
        <div className="brand">
          <span className="logo">◈</span> رصدخانه مجازی محله
        </div>
        <div className="top-meta">
          <span className="badge">مرز محلات: شهرداری تهران · OSM کرج · مشتق خمین</span>
          <span className="muted">سرویس مکانی محلی</span>
          <span className="badge user" style={{ background: '#eef3f6', color: '#1d5940' }}>
            مدیر
          </span>
        </div>
      </header>

      <main className="layout">
        <aside className="side">
          <nav className="steps">
            {([1, 2, 3, 4] as Step[]).map((s) => (
              <button
                key={s}
                className={`step ${step === s ? 'active' : ''} ${step > s ? 'done' : ''}`}
                onClick={() => go(s)}
              >
                {['۱. محله', '۲. مرز', '۳. اجرا', '۴. کارت تصمیم'][s - 1]}
              </button>
            ))}
            <button className={`step ${step === 5 ? 'active' : ''}`} onClick={() => go(5)}>
              مدیریت
            </button>
          </nav>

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
                <button className="btn primary" onClick={() => go(2)}>
                  یافتن مرز
                </button>
                <button
                  className="btn"
                  onClick={() => {
                    setDrawing(true);
                    go(2);
                  }}
                >
                  رسم دستی مرز
                </button>
              </div>
              <p className="hint">
                مرزهای محلات تهران، کرج و خمین از سرور محلی روی نقشه بارگذاری شده‌اند. محله را روی نقشه انتخاب کنید یا مرز را خودتان رسم کنید. هیچ تحلیلی بدون تأیید مرز اجرا نمی‌شود.
              </p>
              <div className="summary">
                محلهٔ فعلی: «{name}» در {city}. برای دیدن مرز واقعی، محله را از جست‌وجوی نقشه یا از فهرست شهر انتخاب کنید.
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
                      <div className="warn">⚠ این مرز مشتق است؛ برای تحلیل رسمی باید با مرز دقیق جایگزین شود.</div>
                    )}
                    {pickedBoundary.quality === 'confirmed_osm' && (
                      <div className="warn">مرز از OSM تأیید شده است؛ مالکیت رسمی آن را پیش از تصمیم بررسی کنید.</div>
                    )}
                  </div>
                ) : (
                  <div className="cand sel">
                    <div className="t">محله‌ای انتخاب نشده است</div>
                    <div className="m">یک محله را از جست‌وجوی نقشه یا با کلیک روی مرز انتخاب کنید.</div>
                  </div>
                )}
                {points.length > 0 && (
                  <div className="cand">
                    <div className="t">مرز ترسیمی شما — {fa(points.length)} رأس</div>
                    <div className="m">منبع: ترسیم دستی کاربر · سامانهٔ مرجع WGS84</div>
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
                      setDrawing(false);
                    }}
                  >
                    پاک کردن
                  </button>
                </div>
                <label className="file">
                  بارگذاری GeoJSON
                  <input type="file" accept=".geojson,.json" />
                </label>
                <p className="hint">برای رسم، روی نقشه کلیک کنید تا رأس‌ها اضافه شوند؛ سپس «بستن چندضلعی».</p>
              </div>

              <div className="draw-box">
                <h3>ویرایش رأس‌های مرز</h3>
                <div className="row">
                  <button className="btn" disabled={points.length < 3}>
                    ویرایش رأس‌ها
                  </button>
                  <button className="btn ghost" disabled={points.length === 0} onClick={() => setPoints((p) => p.slice(0, -1))}>
                    واگرد
                  </button>
                  <button className="btn ghost" disabled={points.length === 0} onClick={() => setPoints([])}>
                    لغو ویرایش
                  </button>
                </div>
                <p className="hint">
                  رأس را بکشید. روی نقطهٔ کوچک میان دو رأس کلیک کنید تا رأس تازه اضافه شود. دوبارکلیک یا Shift+کلیک روی رأس آن را حذف
                  می‌کند. خودبرخوردی و مساحت زنده بررسی می‌شود.
                </p>
              </div>

              <div className="summary">
                {pickedBoundary
                  ? `${pickedBoundary.name} · ${pickedBoundary.city} — ${BOUNDARY_QUALITY_FA[pickedBoundary.quality]} · مساحت ${fa(pickedBoundary.areaKm2, 2)} کیلومتر مربع`
                  : 'مرزی انتخاب نشده است؛ برای ادامه یک محله یا یک مرز ترسیمی انتخاب کنید.'}
              </div>
              <button className="btn primary wide" disabled={confirmed} onClick={() => setConfirmed(true)}>
                {confirmed ? 'مرز تأیید شده است' : 'تأیید این مرز'}
              </button>
            </section>
          )}

          {step === 3 && (
            <section className="panel">
              <h2>اجرای تحلیل</h2>
              <div className="summary">
                مرز تأییدشده: {name} · {city}
                {pickedBoundary ? ` · ${BOUNDARY_QUALITY_FA[pickedBoundary.quality]} · ${fa(pickedBoundary.areaKm2, 2)} کیلومتر مربع` : ` · ${fa(points.length)} رأس ترسیمی`}
              </div>
              <label>
                پیمایش شهر (برای امتیاز نسبی، T و همتا)
                <select defaultValue="">
                  <option value="">بدون پیمایش</option>
                  <option value="sweep_demo">تهران — ۱۴۰۵/۰۹/۰۱</option>
                </select>
              </label>
              <button className="btn ghost small">اجرای پیمایش تازه برای این شهر</button>

              <details className="bundle" open>
                <summary>
                  بسته داده (اختیاری) <span className="st">۲ فایل از ۶</span>
                </summary>
                <p className="hint">
                  هر فایل هنگام بارگذاری بررسی می‌شود. فایل نبود، شاخص‌های وابسته «داده ناکافی» می‌گیرند؛ هیچ عددی فرض نمی‌شود.
                </p>
                <div className="bundle-list">
                  {OBS_DEMO_BUNDLE.map((b) => (
                    <div className="brow" key={b.name}>
                      <div>
                        <div className="nm">{b.name}</div>
                        <div>{b.indicators.map((x) => (
                          <span className="chip" key={x}>
                            {x}
                          </span>
                        ))}</div>
                      </div>
                      <div className="acts">
                        <span className={`bst ${b.present ? 'ok' : 'none'}`}>{b.present ? '✓ بارگذاری‌شده' : '— نیست'}</span>
                      </div>
                    </div>
                  ))}
                </div>
                <label className="file">
                  افزودن چند فایل با نام استاندارد
                  <input type="file" multiple />
                </label>
              </details>

              <div className="grid2">
                <label>
                  پوشه داده روی سرور
                  <input placeholder="data/narmak" />
                </label>
                <label>
                  دوره
                  <input value={period} onChange={(e) => setPeriod(e.target.value)} />
                </label>
              </div>

              <label className="check">
                <input type="checkbox" checked={satellite} onChange={(e) => setSatellite(e.target.checked)} /> لایه‌های ماهواره‌ای (NDVI،
                دمای سطح)
              </label>

              <details className="keys">
                <summary>کلید مدل‌های هوش مصنوعی (اختیاری)</summary>
                <p className="hint">
                  کلیدها فقط برای همین درخواست فرستاده می‌شوند و سرور آن‌ها را ذخیره نمی‌کند. بدون کلید، فرضیه‌ها فقط از کتابخانهٔ علل
                  می‌آیند و منتقد اجرا نمی‌شود.
                </p>
                {['OpenAI', 'Anthropic', 'Gemini'].map((p) => (
                  <div className="keyrow" key={p}>
                    <span>{p.toLowerCase()}</span>
                    <input type="password" placeholder="کلید اختیاری" />
                  </div>
                ))}
                <label className="check">
                  <input type="checkbox" /> نگهداری در همین زبانهٔ مرورگر (sessionStorage)
                </label>
                <label>
                  سقف هزینه (دلار)
                  <input type="number" min={0} step={0.5} value={budget} onChange={(e) => setBudget(Number(e.target.value))} />
                </label>
              </details>

              <button className="btn primary wide" onClick={startRun} disabled={progress != null}>
                اجرای تحلیل
              </button>
              {progress != null && (
                <div className="status">
                  {progress >= 100 ? 'تحلیل کامل شد؛ کارت تصمیم آماده است.' : `در حال اجرا — ${fa(progress)}٪`}
                  <div className="bar">
                    <i style={{ width: `${progress}%` }} />
                  </div>
                </div>
              )}
            </section>
          )}

          {step === 4 && (
            <section className="panel">
              <div className="card-head">
                <h2 style={{ margin: 0 }}>کارت تصمیم — {name}</h2>
                <div className="seg">
                  <button className={view === 'technical' ? 'on' : ''} onClick={() => setView('technical')}>
                    فنی
                  </button>
                  <button className={view === 'public' ? 'on' : ''} onClick={() => setView('public')}>
                    عمومی
                  </button>
                </div>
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
                  <p className="hint">نسخهٔ عمومی: راه‌حل‌محور، بدون رتبه‌بندی محله‌ها و نقشهٔ ریزدانهٔ محرومیت.</p>
                )}
                {renderTab(tab, view)}
              </div>

              <div className="downloads">
                <button className="btn small">کارت (JSON)</button>
                <button className="btn small">کارت فنی (Markdown)</button>
                <button className="btn small">سلول‌ها (GeoJSON)</button>
              </div>
            </section>
          )}

          {step === 5 && (
            <section className="panel">
              <h2>مدیریت</h2>
              <nav className="tabs">
                {(
                  [
                    ['preflight', 'آمادگی'],
                    ['calib', 'کالیبراسیون'],
                    ['users', 'کاربران'],
                    ['audit', 'ممیزی'],
                  ] as Array<[AdminTab, string]>
                ).map(([id, label]) => (
                  <button key={id} className={adminTab === id ? 'on' : ''} onClick={() => setAdminTab(id)}>
                    {label}
                  </button>
                ))}
              </nav>
              <div className="tab-body">
                {adminTab === 'preflight' && (
                  <>
                    <div className="row">
                      <button className="btn small">بررسی دوباره</button>
                      <label className="check">
                        <input type="checkbox" /> بررسی دسترسی شبکه (کندتر)
                      </label>
                    </div>
                    <div className="summary">✓ آماده اجرا · وضعیت کلی: warn</div>
                    {OBS_DEMO_PREFLIGHT.map((c) => {
                      const mark: Record<string, [string, string]> = {
                        ok: ['✓', 's-ok'],
                        warn: ['!', 's-warn'],
                        fail: ['✗', 's-fail'],
                        skip: ['–', 's-skip'],
                      };
                      return (
                        <div className="chk" key={c.name}>
                          <span className={mark[c.status][1]}>{mark[c.status][0]}</span>
                          <div>
                            <b>{c.name}</b> — {c.detail}
                            <br />
                            <span className="bandtag">{c.affects}</span>
                          </div>
                        </div>
                      );
                    })}
                  </>
                )}

                {adminTab === 'calib' && (
                  <>
                    <h3>آستانه‌های فعال</h3>
                    <table>
                      <thead>
                        <tr>
                          <th>آستانه</th>
                          <th>مقدار فعال</th>
                          <th>پیش‌فرض</th>
                          <th>منشأ</th>
                        </tr>
                      </thead>
                      <tbody>
                        {OBS_DEMO_THRESHOLDS.map((t) => (
                          <tr key={t.label}>
                            <td>{t.label}</td>
                            <td>
                              <b>{t.value}</b>
                              {t.changed && <span className="st"> کالیبره‌شده</span>}
                            </td>
                            <td>{t.doc}</td>
                            <td>{t.origin}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <div className="form">
                      <b>کالیبراسیون تازه</b>
                      <label>
                        نوع
                        <select defaultValue="flood_hand">
                          <option value="flood_hand">آستانهٔ HAND سیل‌خیزی (N3)</option>
                          <option value="bands">مرز باندهای امتیاز</option>
                          <option value="equity_gap">آستانهٔ شکاف عدالت فضایی (EG)</option>
                          <option value="min_delta">کمینه تغییر معنادار</option>
                          <option value="v_ref">مقیاس مرجع سرعت تغییر</option>
                        </select>
                      </label>
                      <p className="hint">نیاز: flood_points.geojson در بسته داده</p>
                      <button className="btn small primary">اجرا</button>
                    </div>
                    <h3>نتیجه‌ها</h3>
                    <div className="item">
                      <div className="t">
                        آستانهٔ HAND سیل‌خیزی (N3) <span className="st">پذیرفته</span>
                      </div>
                      <div className="m">۱۴۰۵/۰۹/۱۸ ۱۱:۲۰ · اعمال‌شده توسط مدیر</div>
                      <div className="summary">پیشنهاد: ۳ متر (AUC ۰٫۷۳۴ [۰٫۶۶۴–۰٫۸۰۴]) · فعلی: ۵ متر، AUC ۰٫۶۹۸</div>
                    </div>
                  </>
                )}

                {adminTab === 'users' && (
                  <>
                    <div className="form">
                      <b>کاربر تازه</b>
                      <div className="grid2">
                        <label>
                          نام کاربری
                          <input placeholder="نام کاربری" />
                        </label>
                        <label>
                          نقش
                          <select defaultValue="viewer">
                            <option value="viewer">ناظر</option>
                            <option value="analyst">تحلیلگر</option>
                            <option value="admin">مدیر</option>
                          </select>
                        </label>
                      </div>
                      <button className="btn small primary">ساخت و نمایش توکن</button>
                    </div>
                    <table>
                      <thead>
                        <tr>
                          <th>کاربر</th>
                          <th>نقش</th>
                          <th>آخرین استفاده</th>
                          <th></th>
                        </tr>
                      </thead>
                      <tbody>
                        {OBS_DEMO_USERS.map((u) => (
                          <tr key={u.username}>
                            <td>
                              {u.username}
                              {!u.active && <span className="st"> غیرفعال</span>}
                            </td>
                            <td>{u.role}</td>
                            <td>{u.last}</td>
                            <td>
                              <button className="btn small ghost">توکن تازه</button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </>
                )}

                {adminTab === 'audit' && (
                  <table>
                    <thead>
                      <tr>
                        <th>زمان</th>
                        <th>کاربر</th>
                        <th>کار</th>
                        <th>نتیجه</th>
                      </tr>
                    </thead>
                    <tbody>
                      {OBS_DEMO_AUDIT.map((r) => (
                        <tr key={r.ts + r.action}>
                          <td>{r.ts}</td>
                          <td>
                            {r.user}
                            <br />
                            <span className="bandtag">{r.role}</span>
                          </td>
                          <td style={{ direction: 'ltr', textAlign: 'right', fontSize: 11 }}>{r.action}</td>
                          <td style={{ color: r.status >= 400 ? '#b03a3e' : '#0e7a5c' }}>{fa(r.status)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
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
              onSelectNeighborhood={(value) => {
                setPickedBoundary(value);
                setName(value.name);
                setCity(value.city);
                if (step === 1) setStep(2);
              }}
            />
          </div>
          <div className="map-note">
            <span>
              {drawing
                ? `حالت ترسیم: روی نقشه کلیک کنید تا رأس اضافه شود (${fa(points.length)} نقطه)`
                : pickedBoundary
                  ? `مرز انتخاب‌شده: ${pickedBoundary.name} — ${pickedBoundary.city}${pickedBoundary.areaKm2 != null ? ` · ${fa(pickedBoundary.areaKm2, 2)} کیلومتر مربع` : ''}`
                  : `${name} · ${city} — مرز انتخاب‌شده`}
            </span>
          </div>
        </section>
      </main>
    </div>
  );
}

/* ------------------------------------------------------------- تب‌های کارت */
function renderTab(tab: Tab, view: 'technical' | 'public') {
  if (tab === 'summary') return <SummaryTab view={view} />;
  if (tab === 'chains') return <ChainsTab />;
  if (tab === 'gaps') return <GapsTab view={view} />;
  if (tab === 'equity') return <EquityTab />;
  if (tab === 'monitor') return <MonitorTab view={view} />;
  if (tab === 'data') return <DataTab />;
  return <ProvTab />;
}

function SummaryTab({ view }: { view: 'technical' | 'public' }) {
  const k = OBS_DEMO_KQTR;
  const critic = OBS_DEMO_CRITIC;
  return (
    <>
      <div className="kpis">
        <div className="kpi">
          <div className="k">K — ظرفیت</div>
          <div className="v">{fa(k.K.score)}</div>
          <div className="s">
            بازه {fa(k.K.ci[0])}–{fa(k.K.ci[1])} · {k.K.band}
          </div>
        </div>
        <div className="kpi">
          <div className="k">Q — کیفیت محقق‌شده</div>
          <div className="v">{fa(k.Q.score)}</div>
          <div className="s">{k.Q.label_fa}</div>
        </div>
        <div className="kpi">
          <div className="k">T — توان تبدیل</div>
          <div className="v">{k.T.status === 'ok' ? fa(k.T.T, 2) : '—'}</div>
          <div className="s">
            {k.T.status === 'ok' ? `${k.T.verdict} (n=${fa(k.T.n_reference)})` : '—'}
          </div>
        </div>
        <div className="kpi">
          <div className="k">R — بازتولید</div>
          <div className="v">{k.R.status === 'ok' ? k.R.trend_fa : '—'}</div>
          <div className="s" />
        </div>
      </div>

      {view === 'technical' && (
        <>
          <h3>نیمرخ هشت سرمایه (نقطه: امتیاز؛ نوار: بازهٔ ۹۰٪)</h3>
          <div className="prof">
            {OBS_DEMO_CAPITALS.map((p) => (
              <div className="prow" key={p.code}>
                <div>
                  {p.name_fa}
                  <div className="bandtag">
                    {p.overall.band || 'اندازه‌گیری‌نشده'} · پوشش {fa(Number(p.coverage.split('/')[0]))}/{fa(Number(p.coverage.split('/')[1]))}
                  </div>
                </div>
                <Track score={p.overall.score} ci={p.overall.ci} />
                <div>{fa(p.overall.score)}</div>
              </div>
            ))}
          </div>
        </>
      )}

      <div className={`verdict v-${critic.verdict}`}>
        منتقد: <b>{{ pass: 'تأیید', block: 'توقف انتشار', revise: 'نیازمند اصلاح', not_run: 'اجرا نشد' }[critic.verdict]}</b>
        {critic.reason ? ` — ${critic.reason}` : ''}
      </div>
    </>
  );
}

function ChainsTab() {
  const gaps = OBS_DEMO_DOMAINS.flatMap((d) =>
    d.gaps.filter((g) => g.drop > 10).map((g) => ({ ...g, domain: d.name_fa })),
  ).sort((a, b) => b.drop - a.drop);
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
          {OBS_DEMO_DOMAINS.map((d) => (
            <tr key={d.key}>
              <td>{d.name_fa}</td>
              {RING_KEYS.map((r) => {
                const x = d.rings[r as keyof typeof d.rings];
                return (
                  <td
                    key={r}
                    className="sc"
                    style={{ background: x.score == null ? '#f3f5f7' : `${bandColor(x.score)}55` }}
                    title={STATUS[x.status]}
                  >
                    {fa(x.score)}
                    <br />
                    <span className="st">{STATUS[x.status]}</span>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <h3>شکاف‌های مهم زنجیره</h3>
      {gaps.length ? (
        gaps.map((g) => (
          <div className="item" key={`${g.domain}-${g.from}-${g.to}`}>
            <div className="t">
              {g.domain}: {RING[g.from]} ← {RING[g.to]}
            </div>
            <div className="m">
              افت {fa(g.drop)} امتیاز · {g.significant ? 'معنادار (بازه‌ها جدا)' : 'بازه‌ها هم‌پوشان'} · اعتبار: {STATUS[g.validity]}
            </div>
          </div>
        ))
      ) : (
        <p className="hint">شکاف بیش از ۱۰ امتیاز میان حلقه‌های سنجیده‌شده نیست.</p>
      )}
      <p className="hint">
        شکاف ظرفیت→دسترسی همیشه معتبر است؛ شکاف‌های استفاده، تجربه و پیامد در حالت آنلاین پراکسی یا فرضیه‌اند.
      </p>
    </>
  );
}

function GapsTab({ view }: { view: 'technical' | 'public' }) {
  return (
    <>
      <h3>گلوگاه‌ها</h3>
      {OBS_DEMO_BOTTLENECKS.slice(0, 12).map((g) => (
        <div className="item" key={g.name_fa}>
          <div className="t">
            {g.name_fa} <span className={`tier ${TIER[g.tier]}`}>سطح {fa(g.tier)}</span>{' '}
            <span className="st">{g.status === 'hypothesis' ? 'فرضیه' : 'تشخیص'}</span>
          </div>
          <div className="m">
            {g.score != null
              ? `امتیاز ${fa(g.score)} (${fa(g.score_ci?.[0])}–${fa(g.score_ci?.[1])}) · ${g.band}`
              : `افت زنجیره ${fa(g.drop)}`}
          </div>
        </div>
      ))}

      {view === 'technical' && (
        <>
          <h3>اولویت‌بندی</h3>
          <table>
            <thead>
              <tr>
                <th>رتبه</th>
                <th>شاخص</th>
                <th>P<sub>eq</sub></th>
                <th>پایداری رتبه</th>
                <th>صف</th>
              </tr>
            </thead>
            <tbody>
              {OBS_DEMO_PRIORITIES.map((r) => (
                <tr key={r.indicator_id}>
                  <td>{fa(r.rank)}</td>
                  <td>
                    {r.indicator_id}
                    {r.hypothesis_only ? <span className="st"> فرضیه</span> : null}
                  </td>
                  <td>{fa(r.P_eq, 2)}</td>
                  <td>
                    {fa(r.rank_stability * 100)}٪{r.stable ? '' : ' ⚠'}
                  </td>
                  <td>{r.queue === 'actionable' ? 'قابل اقدام' : 'نیازمند اختیار/منابع'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      <h3>فرضیه‌های رقیب</h3>
      {OBS_DEMO_HYPOTHESES.map((h) => (
        <div className="item" key={h.pattern_fa}>
          <div className="t">{h.pattern_fa}</div>
          <ul>
            {h.candidate_causes.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </div>
      ))}

      <h3>شناسنامهٔ اقدام‌های پیشنهادی</h3>
      {OBS_DEMO_PASSPORTS.map((p) => (
        <div className="item" key={p.intervention}>
          <div className="t">{p.intervention}</div>
          <div className="m">
            طرح: {p.design} · MDE ≈ {fa(p.mde_score_units, 1)} امتیاز ·{' '}
            {p.status === 'small_pilot_only' ? 'فقط آزمایش کوچک' : p.status === 'eligible' ? 'مجاز' : 'نیازمند بازبینی'} · گروه
            مقایسه: {p.comparison_group}
          </div>
          {p.rules.map((r) => (
            <div className={`rule ${r.action === 'block' ? '' : 'rv'}`} key={r.rule_id}>
              قاعدهٔ {r.rule_id}: {r.reason_fa}
            </div>
          ))}
          <ul>
            {p.stop_rules.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </div>
      ))}
    </>
  );
}

function EquityTab() {
  const { peers } = OBS_DEMO_COVERAGE;
  return (
    <>
      <h3>عدالت فضایی درون محله</h3>
      {Object.entries(OBS_DEMO_EQUITY).map(([key, v]) =>
        'EG' in v ? (
          <div className="item" key={key}>
            <div className="t">
              {key} — EG {fa(v.EG)}{' '}
              {v.unequal ? (
                <span className="st" style={{ color: '#b03a3e' }}>
                  نابرابر
                </span>
              ) : (
                <span className="st">حکم نابرابری صادر نمی‌شود</span>
              )}
            </div>
            <div className="m">
              گروه پایین {fa(v.group_low.value)} ({fa(v.group_low.ci[0])}–{fa(v.group_low.ci[1])}) · گروه بالا {fa(v.group_high.value)} (
              {fa(v.group_high.ci[0])}–{fa(v.group_high.ci[1])})
              <br />
              {v.note_fa}
            </div>
          </div>
        ) : (
          <div className="item" key={key}>
            <div className="m">
              {key}: {v.status}
            </div>
          </div>
        ),
      )}
      <p className="hint">عدالت بر اساس درآمد، جنسیت، سکونت و مهاجرت اندازه‌گیری‌نشده است (ریزداده گروهی آنلاین وجود ندارد).</p>
      <h3>گروه همتا</h3>
      <div className="summary">
        {fa(peers.n)} محلهٔ همتا · کیفیت همسان‌سازی: {peers.match_quality} · ویژگی‌ها: {peers.keys_used.join('، ')}
      </div>
    </>
  );
}

function MonitorTab({ view }: { view: 'technical' | 'public' }) {
  const { monitoring, learning } = OBS_DEMO_COVERAGE;
  return (
    <>
      <h3>هشدارها</h3>
      {monitoring.alerts.map((a) => (
        <div className={`alert ${a.severity}`} key={a.text_fa}>
          {a.text_fa}
        </div>
      ))}
      <p className="hint">
        مقایسه با تحلیل {monitoring.previous.period}: {fa(monitoring.n_significant)} تغییر معنادار.
      </p>

      <table>
        <thead>
          <tr>
            <th>شاخص</th>
            <th>قبل</th>
            <th>اکنون</th>
            <th>تغییر</th>
          </tr>
        </thead>
        <tbody>
          {monitoring.changes
            .filter((x) => x.significant)
            .map((x) => (
              <tr key={x.indicator_id}>
                <td>{x.indicator_id}</td>
                <td>{fa(x.prev)}</td>
                <td>{fa(x.cur)}</td>
                <td style={{ color: x.delta < 0 ? '#b03a3e' : '#0e7a5c' }}>
                  {x.delta > 0 ? '+' : ''}
                  {fa(x.delta, 1)}
                </td>
              </tr>
            ))}
        </tbody>
      </table>

      <h3>روند K و Q</h3>
      <HistSvg rows={OBS_DEMO_HISTORY} />

      {view === 'technical' && (
        <>
          <h3>
            یادگیری نهادی <span className="st">سطح اتکا ۰</span>
          </h3>
          <div className="kpis">
            <div className="kpi">
              <div className="k">L(t) سرعت یادگیری</div>
              <div className="v">{fa(learning.L_t, 2)}</div>
              <div className="s">تصمیم‌های نیازمند اصلاح: {fa(learning.n_need_correction)}</div>
            </div>
            <div className="kpi">
              <div className="k">V(t) سرعت تغییر</div>
              <div className="v">{fa(learning.V_t, 1)}</div>
              <div className="s">{learning.slower_than_change ? '⚠ یادگیری کندتر از تغییر' : `مرجع ${fa(learning.V_ref)}`}</div>
            </div>
          </div>
          <div className="prof">
            {Object.entries(learning.capabilities).map(([key, v]) => {
              const lab: Record<string, string> = {
                S_sensing: 'حسگری',
                I_interpretation: 'تفسیر',
                F_feedback: 'بازخورد',
                A_adaptation: 'انطباق',
                M_memory: 'حافظه',
              };
              return (
                <div className="prow" key={key}>
                  <div>{lab[key] || key}</div>
                  <Track score={v * 100} ci={null} />
                  <div>{fa(v * 100)}٪</div>
                </div>
              );
            })}
          </div>
          <p className="hint">{learning.note_fa}</p>
        </>
      )}

      <h3>مداخلات و قواعد حافظه</h3>
      {OBS_DEMO_PASSPORTS.map((p) => (
        <div className="item" key={p.intervention_id}>
          <div className="t">
            {p.intervention} <span className="st">{DSTAT.proposed}</span>
          </div>
          <div className="m">
            وضعیت شواهد:{' '}
            {{ small_pilot_only: 'فقط آزمایش کوچک', eligible: 'مجاز', blocked_by_rule: 'متوقف با قاعده', requires_review: 'نیازمند بازبینی' }[
              p.status
            ] || p.status}
          </div>
          {p.rules.map((r) => (
            <div className={`rule ${r.action === 'block' ? '' : 'rv'}`} key={r.rule_id}>
              قاعدهٔ {r.rule_id} ({r.action}): {r.reason_fa}
            </div>
          ))}
        </div>
      ))}

      <div className="form">
        <b>ثبت تصمیم</b>
        <textarea placeholder="شرح تصمیم" />
        <label>
          مداخلهٔ مرتبط
          <select defaultValue="">
            <option value="">—</option>
            {OBS_DEMO_PASSPORTS.map((p) => (
              <option key={p.intervention_id} value={p.intervention_id}>
                {p.intervention}
              </option>
            ))}
          </select>
        </label>
        <label>
          شواهد (شناسه‌های snapshot، با ویرگول)
          <input />
        </label>
        <label>
          گزینه‌های ردشده (هر خط یکی)
          <textarea />
        </label>
        <div className="grid2">
          <label>
            تاریخ بازبینی
            <input type="date" />
          </label>
          <label className="check">
            <input type="checkbox" /> نیازمند اصلاح
          </label>
        </div>
        <button className="btn primary">ثبت</button>
      </div>
    </>
  );
}

function DataTab() {
  return (
    <>
      <p className="hint">
        این شاخص‌ها بدون عدد گزارش شده‌اند. برای ارتقا، دادهٔ ورودی یا سنجش میدانی کوتاه لازم است.
      </p>
      <table>
        <thead>
          <tr>
            <th>شاخص</th>
            <th>وضعیت</th>
            <th>دلیل</th>
          </tr>
        </thead>
        <tbody>
          {OBS_DEMO_DATA_GAPS.map((d) => (
            <tr key={d.indicator_id}>
              <td>
                {d.indicator_id}
                <br />
                <span className="bandtag">{d.name_fa}</span>
              </td>
              <td>
                <span className="st">
                  {{ unmeasured: 'اندازه‌گیری‌نشده', insufficient_data: 'داده ناکافی', pending: 'پیاده‌نشده' }[d.status] || d.status}
                </span>
              </td>
              <td>{d.reason}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function ProvTab() {
  const p = OBS_DEMO_PROVENANCE;
  return (
    <>
      <div className="summary">
        رجیستری: {p.registry_version} · پیمایش: {p.sweep.status} · تناقض‌های ثبت‌شده: {fa(p.n_contradictions)} · فراخوان مدل:{' '}
        {fa(p.llm_calls)} · هزینه {fa(p.spent, 3)} دلار
      </div>
      {p.warnings.map((w) => (
        <div className="warn" key={w}>
          ⚠ {w}
        </div>
      ))}
      <h3>تناقض‌ها در گراف شواهد</h3>
      {p.contradictions.map((e) => (
        <div className="item" key={e.from}>
          <div className="m">
            {e.from} ⟂ {e.to} — {e.reason}
          </div>
        </div>
      ))}
    </>
  );
}
