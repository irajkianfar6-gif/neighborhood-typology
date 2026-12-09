# وضعیت پیادهسازی نسبت به سند معماری (نسخه ۰.۲)

| بخش سند | وضعیت | مسیر |
|---|---|---|
| رجیستری ۴۰ شاخص + schema + نسخهبندی | ✅ | registry/ |
| L0 مکان: Nominatim، هگز، گراف پیاده، بافر و حساسیت مرز | ✅ | spatial/، pipeline.run_sensitivity |
| L1 اتصال: OSM، Overpass jobs، CAMS، Sentinel-2، Landsat، Ookla، Mapillary، اسناد وب/PDF، GTFS | ✅ کد؛ اجرای زنده باید در محیط کاربر آزموده شود | connectors/ |
| بارگذاری کارفرما (۱۲ نوع) با تاریخ شمسی | ✅ | connectors/uploads.py |
| شاخصها: ۲۶ ماژول + پیمایش (۶ شاخص) + مسیر عمومی مقدار اداری | ✅ | indicators/، survey/ |
| استخراج AI بدون توهم (schema، evidence_span، اعتبارسنجی مجدد) | ✅ | ai/extraction.py |
| بینایی ماشین تصویر خیابان | ✅ | ai/vision.py |
| استانداردسازی، بوتاسترپ، EvidenceScore، کالیبراسیون اسپیرمن/CV-RMSE | ✅ | core/، calibration/ |
| زنجیره C-A-U-E-O دامنهای + شکاف با بازه مونتکارلو | ✅ (انتظار خام تا مدل همتا) | aggregate/chains.py |
| K، Q، T (OLS همتا)، R (دو دوره)، گروه همتا kNN، رتبه سطح ۳ | ✅ | aggregate/citywide.py |
| موتور عدالت (قاعده ۱۵ / ۵۰ / عدمهمپوشانی) | ✅ | aggregate/equity.py |
| گراف شواهد و تناقض | ✅ | evidence_graph/ |
| تجویز: خانواده مداخله، P و P_eq، ۷ فیلتر، فرضیه رقیب، کارت تصمیم ۱۲جزئی | ✅ | diagnose/ |
| گیت انتشار ۴ سطحی، version diff، decision log | ✅ | publish/، storage.py |
| API، CLI، Docker، CI، Dagster، PostGIS | ✅ (Dagster/PostGIS اسکلت عملیاتی، آزموده نشده) | publish/api.py، orchestration/، storage_pg.py |
| MRP/مدل بیزی ناحیه کوچک | ⏳ نیازمند PyMC و داده پیمایش واقعی | — |
| استنتاج علّی DiD/کنترل مصنوعی | ⏳ نیازمند داده پنلی چنددورهای پایلوت | — |
| VIIRS شبتاب در E1 | ⏳ نیازمند حساب EOG | — |
| رابط وب | ⏳ مرحله بعد | — |
