"""تجمیع سرمایه‌ها و «سلامت داده» محله (بخش ۳۲-۳ سند)."""
from __future__ import annotations

from ..core.silence import capital_score

CAPITAL_NAMES = {"H": "انسانی", "S": "اجتماعی", "E": "اقتصادی", "P": "کالبدی", "N": "طبیعی",
                 "C": "فرهنگی", "G": "نهادی/حکمرانی", "R": "شبکه‌ای"}


def aggregate_capitals(observations: list, specs: dict, min_valid: int = 3) -> dict:
    out = {}
    for c in "HSEPNCGR":
        obs = [o for o in observations if specs[o.indicator_id].capital == c]
        r = capital_score(obs, min_valid=min_valid, capital=c)
        r["name_fa"] = CAPITAL_NAMES[c]
        out[c] = r
    return out


def data_health(observations: list, frame_warnings: list, source_status: dict,
                hex_unconnected_share: float) -> dict:
    n = len(observations)
    comp = [o for o in observations if o.status == "computed"]
    coverage = len(comp) / n if n else 0.0
    fresh = (sum(1.0 for o in comp if "stale_source" not in o.warnings) / len(comp)) if comp else 0.0
    spatial = max(0.0, 1.0 - hex_unconnected_share)
    streams_ok = sum(1 for s in source_status.values() if s["ok"])
    diversity = min(1.0, streams_ok / 5.0)
    adequacy = (sum(1.0 for o in comp if o.ci_low is not None) / len(comp)) if comp else 0.0
    prov = (sum(1.0 for o in comp if o.provenance is not None) / len(comp)) if comp else 0.0
    dims = {"indicator_coverage": coverage, "freshness": fresh, "spatial_coverage": spatial,
            "source_diversity": diversity, "sample_adequacy": adequacy, "provenance_quality": prov}
    wts = {"indicator_coverage": .25, "freshness": .20, "spatial_coverage": .20,
           "source_diversity": .15, "sample_adequacy": .10, "provenance_quality": .10}
    score = round(100 * sum(dims[k] * wts[k] for k in dims), 1)
    if score >= 75:
        verdict = "قابل استفاده برای تشخیص و برنامه‌ریزی سبک؛ هنوز بدون کالیبراسیون میدانی"
    elif score >= 50:
        verdict = "قابل استفاده برای تشخیص اولیه، ناکافی برای تصمیم پرهزینه"
    else:
        verdict = "فقط برای فهرست شکاف داده و اولویت‌بندی ممیزی میدانی"
    if "population_uniform_fallback" in frame_warnings:
        verdict += "؛ وزن جمعیتی یکنواخت (جمعیت اندازه‌گیری‌نشده)"
    return {"score": score, "dimensions": {k: round(v, 3) for k, v in dims.items()},
            "weights": wts, "verdict_fa": verdict}
