"""فهرست شکاف داده: برای هر شاخص سکوتکرده، چه داده/توافقی لازم است (خروجی فاز ۰ سند)."""
from __future__ import annotations

HINTS = {
    "survey": ("پیمایش ۱۵ گویهای محله (templates/data/survey.csv)", "survey"),
    "business_survey": ("پیمایش کسبوکار", None),
    "census_upload": ("سرشماری بلوکی مرکز آمار (templates/data/census.csv)", "census"),
    "listings_upload": ("آگهیهای مسکن (CSV یا خروجی استخراج AI) + درآمد پروکسی در config", "listings"),
    "complaints_upload": ("داده شکایات ۱۳۷ با تاریخ ثبت/بستهشدن (templates/data/complaints.csv)", "complaints"),
    "hazards_upload": ("لایه رسمی خطر سیل/فرونشست/گسل (GeoJSON)", "hazards"),
    "gtfs_upload": ("GTFS حملونقل عمومی شهر", "gtfs"),
    "street_audit": ("ممیزی تصویر خیابان (nscope audit-images با MAPILLARY_TOKEN و کلید مدل بینایی)", "street_audit"),
    "projects_upload": ("اسناد بودجه/صورتجلسات → nscope extract --kind projects", "projects"),
    "events_upload": ("تقویم رویداد/اخبار محلی → nscope extract --kind events", "events"),
    "admin_values": ("مقدار اداری تأییدشده دستگاه مسئول (templates/data/admin_values.csv)", "admin_values"),
    "ookla": ("Ookla Open Data (pip install neighborscope[ookla])", None),
    "landsat": ("Landsat C2 L2 (pip install neighborscope[rs])", None),
    "sentinel": ("Sentinel-2 L2A (pip install neighborscope[rs])", None),
    "overpass": ("OSM/Overpass (اتصال اینترنت یا mirror داخلی)", None),
    "overpass_jobs": ("OSM/Overpass محدوده وسیع", None),
    "openmeteo": ("Open-Meteo CAMS", None),
}


def data_gaps(observations: list, specs: dict) -> list:
    out = []
    for o in observations:
        if o.status == "computed" and o.value_standardized is not None:
            continue
        s = specs[o.indicator_id]
        needs = []
        for src in s.sources:
            h = HINTS.get(src.connector)
            needs.append({"connector": src.connector, "need_fa": h[0] if h else src.connector,
                          "upload_kind": h[1] if h else None})
        out.append({"indicator_id": o.indicator_id, "name_fa": s.name_fa, "status": o.status,
                    "reason": o.null_reason or ("not_standardized" if o.status == "computed" else None),
                    "registry_status": s.status, "needs": needs})
    return out
