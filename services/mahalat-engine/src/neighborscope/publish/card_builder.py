"""ساخت کارت محله (JSON ماشین‌خوان) از مشاهده‌ها."""
from __future__ import annotations

from .. import PIPELINE_VERSION, __version__

STATUS_FA = {"computed": "محاسبه‌شده", "null_no_data": "اندازه‌گیری‌نشده (بی‌داده)",
             "null_quality_block": "متوقف‌شده به‌دلیل کیفیت", "suppressed": "سرکوب‌شده در انتشار"}
FLAG_FA = {"admin": "اداری/رسمی", "network_model": "مدل شبکه‌ای", "proxy": "پروکسی", "modeled": "مدل‌شده",
           "remote_sensing": "سنجش‌ازدور", "field": "میدانی", "not_measured": "اندازه‌گیری‌نشده"}
REASON_FA = {
    "not_implemented": "هنوز پیاده‌سازی نشده (فاز بعد)",
    "field_survey_required": "فقط با پیمایش میدانی قابل سنجش است",
    "source_unavailable": "منبع داده در دسترس نبود",
    "no_data": "داده‌ای در منبع پیدا نشد",
    "insufficient_coverage": "پوشش داده ناکافی",
    "insufficient_cloud_free_scenes": "تصویر کم‌ابر کافی نیست",
    "incomplete_spatial_coverage": "پوشش مکانی ناقص",
    "reference_bounds_missing": "مرز مرجع استانداردسازی تعریف نشده",
    "reference_bounds_degenerate": "مرز مرجع نامعتبر",
    "upload_required": "نیازمند بارگذاری داده کارفرما/میدانی",
    "income_proxy_missing": "درآمد پروکسی قابل دفاع تنظیم نشده",
    "survey_n_below_min": "تعداد پاسخگوی پیمایش کمتر از حداقل",
    "too_few_records": "رکورد کافی نیست",
    "computation_error": "خطای محاسبه (در لاگ ثبت شد)",
}
ALLOWED_USE = {
    "data_gap_listing": True,
    "field_audit_prioritization": True,
    "low_cost_reversible_decisions": True,
    "budget_allocation": False,
    "neighborhood_ranking": False,
    "causal_claims": False,
    "note_fa": "شواهد حداکثر سطح ۲ (بدون کالیبراسیون میدانی): مناسب پایلوت سبک و برگشت‌پذیر، "
               "نه تخصیص بودجه یا ادعای علّی.",
}


def build_card(analysis_id, hood, period, observations, specs, capitals, health, source_status,
               frame_info, cfg, generated_at, extra: dict | None = None) -> dict:
    rows = []
    for o in observations:
        s = specs[o.indicator_id]
        comp = o.components or {}
        rows.append({
            "indicator_id": o.indicator_id, "name_fa": s.name_fa, "capital": s.capital,
            "chain_link": s.chain_link, "role": s.role, "direction": s.direction,
            "registry_status": s.status, "status": o.status, "status_fa": STATUS_FA[o.status],
            "value_raw": o.value_raw, "raw_unit": o.raw_unit,
            "raw_ci": None if o.ci_low is None else [o.ci_low, o.ci_high],
            "value_standardized": o.value_standardized,
            "std_ci": comp.get("std_ci") if o.status == "computed" else None,
            "n": o.n, "reliability_tier": o.reliability_tier, "evidence_score": o.evidence_score,
            "source_flag": o.source_flag, "source_flag_fa": FLAG_FA[o.source_flag],
            "null_reason": o.null_reason, "null_reason_fa": REASON_FA.get(o.null_reason, o.null_reason),
            "warnings": o.warnings,
            "components": {k: v for k, v in comp.items() if k not in ("hex_within", "hex_values", "hex_score")},
            "public_sensitive": bool(getattr(s, "public_sensitive", False)),
            "method_version": s.method_version, "notes_fa": getattr(s, "notes_fa", None),
            "last_updated": None if o.provenance is None else o.provenance.retrieved_at.date().isoformat(),
            "provenance": None if o.provenance is None else o.provenance.model_dump(mode="json"),
        })
    counts = {
        "total": len(rows),
        "computed": sum(r["status"] == "computed" for r in rows),
        "computed_unstandardized": sum(r["status"] == "computed" and r["value_standardized"] is None for r in rows),
        "field": sum(r["status"] == "computed" and r["source_flag"] == "field" for r in rows),
        "computed_proxy": sum(r["status"] == "computed" and r["source_flag"] in ("proxy", "modeled") for r in rows),
        "quality_blocked": sum(r["status"] == "null_quality_block" for r in rows),
        "not_measured": sum(r["status"] == "null_no_data" for r in rows),
        "field_only": sum(r["registry_status"] == "unmeasured" and r["status"] != "computed" for r in rows),
    }
    summary_fa = (f"از {counts['total']} شاخص، {counts['computed']} شاخص محاسبه شد "
                  f"({counts['computed_proxy']} پروکسی/مدلشده، {counts['field']} میدانی، "
                  f"{counts['computed_unstandardized']} بدون استانداردسازی تا قفل مرز شهری)، "
                  f"{counts['quality_blocked']} مورد بهدلیل کیفیت متوقف شد و {counts['not_measured']} مورد "
                  f"«اندازهگیرینشده» ماند ({counts['field_only']} مورد فقط با پیمایش میدانی).")
    extra = extra or {}
    max_tier = max([r["reliability_tier"] for r in rows if r["status"] == "computed"], default=0)
    allowed = dict(ALLOWED_USE)
    if max_tier >= 3:
        allowed["medium_cost_decisions_for_tier3_indicators"] = True
        allowed["note_fa"] = ("برخی شاخصها کالیبره/میدانی (سطح ۳) هستند: تصمیم اجرایی متوسط فقط برای همانها؛ "
                              "تخصیص بودجه جدی نیازمند شواهد سطح ۴ (ارزیابی شبهتجربی) است.")
    card = {
        "card_schema": "neighborscope.card.v0.2",
        "analysis_id": analysis_id, "pipeline_version": PIPELINE_VERSION, "package_version": __version__,
        "generated_at": generated_at, "period": period,
        "hood": {"location_id": str(hood.location_id), "name_fa": hood.name_fa,
                 "boundary_source": hood.boundary_source, "boundary_confidence": hood.boundary_confidence,
                 **frame_info},
        "reference_bounds_status": cfg["reference_distribution"].get("status"),
        "summary_fa": summary_fa, "counts": counts, "data_health": health,
        "capitals": capitals, "indicators": rows, "sources": source_status,
        "allowed_use": allowed, "access_level": 4,
        "global_warnings": [w for w in [
            "reference_bounds_provisional_normative" if cfg["reference_distribution"].get("status", "").startswith("provisional") else None,
            "no_field_calibration", "boundary_requires_user_confirmation"
            if (hood.boundary_confidence or 0) < 0.8 else None] if w],
    }
    card.update(extra)
    if card.get("calibration"):
        card["global_warnings"] = [g for g in card["global_warnings"] if g != "no_field_calibration"]
    return card
