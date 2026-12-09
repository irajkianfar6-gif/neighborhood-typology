# مَحَلهاسکوپ (NeighborScope) — نسخه ۰.۲

موتور شواهد چندمنبعی برای سنجش، تشخیص و تجویز کیفیت محلات ایران. هر عدد با **بازه اطمینان، سطح اتکا،
امتیاز شواهد، پرچم منشأ و تبار داده** ساخته میشود؛ شاخص بیداده «اندازهگیرینشده» میماند (حق سکوت).

وضعیت کامل نسبت به سند معماری: [docs/STATUS.md](docs/STATUS.md) · تغییرات: [CHANGELOG.md](CHANGELOG.md)

## جریان کار
```
نام/مرز محله ─► داده باز (OSM، Sentinel-2، Landsat، CAMS، Ookla، POI اشتغال)
              ─► بارگذاری کارفرما (پیمایش، سرشماری، ۱۳۷، آگهی، GTFS، لایه خطر، مقدار اداری، نقاط میدانی)
              ─► استخراج AI با کلید کاربر (اسناد → پروژه/رویداد/آگهی؛ تصویر خیابان → ممیزی)
              ─► ۴۰ شاخص ─► کالیبراسیون ─► زنجیره C→A→U→E→O ─► K/Q ─► عدالت ─► تشخیص و تجویز
              ─► کارت تصمیم ۱۲جزئی ─► گراف شواهد و تناقض ─► حساسیت مرز ─► گیت انتشار ۴ سطحی
سطح شهر: گروه همتا ─► T ─► R (دو دوره) ─► رتبه (فقط سطح ۳) ─► مرزهای صدکی (freeze-bounds)
```

## پوشش شاخصها
| منبع | شاخصها |
|---|---|
| داده باز بدون کلید | H5، C4، P2، P3، P4، R3، E2، C1، N2، R2 |
| سنجشازدور (`[rs]`) و Ookla (`[ookla]`) | N1، N3، R1 |
| بارگذاری کارفرما | H1، C3 (سرشماری)، E1، E4 (آگهی)، G1، N5 (۱۳۷)، N4 (لایه خطر)، R2/R3 با GTFS |
| پیمایش میدانی ۱۵ گویهای | S1–S5، C5 (+ سنجههای استفاده/تجربه زنجیره) |
| استخراج AI از اسناد | G2، G4، G5، C2 |
| بینایی ماشین تصویر خیابان | P1، P5، مؤلفه سایه P2 |
| مقدار اداری تأییدشده (`admin_values`) | H2، H3، H4، E3، G3، R4، R5 و هر شاخص دیگر (بهعنوان جریان دوم برای همگرایی) |
| فقط پیمایش کسبوکار | E5 |

## نصب و اجرا
```bash
pip install -e ".[api,dev]"           # هسته + API
pip install -e ".[rs,ookla,docs]"     # اختیاری: Sentinel/Landsat، Ookla، PDF
export NSCOPE_CONTACT_EMAIL=you@org.ir

nscope validate-registry && pytest -q
nscope snapshot tests/reproducibility/snapshots/synthetic_hood --out data/outputs   # اجرای آفلاین کامل

nscope resolve "هرندی" --city تهران
nscope analyze --name "هرندی" --city تهران --period 2026Q4 \
   --upload survey=survey.csv --upload complaints=c137.csv --upload gtfs=tehran_gtfs.zip
nscope templates my_templates/                     # قالبهای CSV بارگذاری

# استخراج AI (کلید فقط از محیط/درخواست؛ ذخیره نمیشود)
export AI_PROVIDER=openai_compatible AI_MODEL=... AI_API_KEY=...
nscope extract --kind projects --url https://.../minutes.pdf --out projects.json
nscope audit-images --boundary hood.geojson --out audit.json   # نیازمند MAPILLARY_TOKEN

# سطح شهر
nscope batch --hoods hoods.yaml --period 2026Q4 --citywide
nscope freeze-bounds --period 2026Q4
nscope diff data/outputs/A-2026Q3-x data/outputs/A-2026Q4-y      # خروج ۲ = بازبینی لازم
nscope log-decision --analysis A-... --diagnosis D-01-green_space --decision "ممیزی میدانی" --review-date 2027-03-31
nscope serve                                                     # API
```

## API (انتخابی)
`POST /uploads/{kind}` · `POST /analyses` (با `uploads: {kind: upload_id}`) · `GET /jobs/{id}` ·
`GET /analyses/{id}/card?level=1..4` · `/indicators` · `/chains` · `/diagnosis` · `/prescriptions` · `/equity` ·
`/sensitivity` · `/data-gaps` · `/evidence` · `/hexes` · `/provenance` · `POST /citywide` · `GET /diff` ·
`POST|GET /decisions` · `POST /extract` (سرآیند `X-AI-Key`) · `GET /registry`

## قواعد غیرقابلمذاکره (در کد اعمال شده)
1. حق سکوت در validator مدل داده و قید پایگاه داده.
2. داده میدانی/مدلشده بدون بازه اطمینان رد میشود.
3. شکست منبع یا نبود بارگذاری = سکوت با دلیل صریح، نه عدد صفر.
4. AI فقط استخراجگر: رکورد بدون `evidence_span` موجود در متن منبع رد میشود (هنگام استخراج و دوباره هنگام بارگذاری).
5. تناقض منابع حذف نمیشود؛ در گراف شواهد ذخیره و نمایش داده میشود.
6. کارت تصمیم فرضیه و طرح آزمون است، نه حکم علّی؛ اقدام پرهزینه با شواهد ناکافی به «ممیزی میدانی اول» تبدیل میشود.
7. رتبه محلات، T و تفکیک گروههای کوچک هرگز در سطح عمومی منتشر نمیشوند.

## محدودیتهای صادقانه
- مرزهای استانداردسازی موقتاند تا `freeze-bounds` روی ≥۱۰ محله؛ E1 تا آن زمان بدون مقدار استاندارد است.
- انتظار زنجیره «خام» است تا مدل همتا؛ T فقط با ≥۱۰ محله، R فقط با ≥۲ دوره.
- MRP، استنتاج علّی (DiD) و شبتاب VIIRS هنوز پیادهسازی نشدهاند (docs/STATUS.md).
- اتصالدهندههای زنده در محیط توسعه بدون اینترنت فقط با snapshot آزموده شدهاند؛ `pytest -m live` را در محیط خود اجرا کنید.
- snapshot موجود کاملاً ساختگی است.
