"""N2: میانگین PM2.5 (µg/m³) در پنجره ۹۲ روز اخیر از مدل CAMS. جهت منفی.

بازه اطمینان: بوت‌استرپ بلوکی ۷روزه روی میانگین روزانه (برای خودهمبستگی زمانی).
این مقدار بین محلات نزدیک تقریباً یکسان است و برای مقایسه درون‌شهری مناسب نیست.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from ..core.context import computed_obs, null_obs

SPEC_ID = "N2"
REQUIRES = ["openmeteo"]
MIN_DAYS = 60
BLOCK = 7


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["openmeteo"]
    by_day = defaultdict(list)
    for t, v in zip(b.payload.get("times", []), b.payload.get("pm2_5", [])):
        if v is not None:
            by_day[t[:10]].append(float(v))
    days = sorted(d for d, vs in by_day.items() if len(vs) >= 18)
    daily = np.asarray([np.mean(by_day[d]) for d in days])
    if len(daily) < MIN_DAYS:
        return null_obs(spec, hood, ctx, "insufficient_coverage", "modeled",
                        status="null_quality_block", warnings=[f"only_{len(daily)}_valid_days"])
    rng = np.random.default_rng(ctx.seed)
    nb = int(np.ceil(len(daily) / BLOCK))
    starts_max = len(daily) - BLOCK
    sims = []
    for _ in range(ctx.cfg["bootstrap"]["n_resamples"]):
        st = rng.integers(0, starts_max + 1, nb)
        sims.append(np.concatenate([daily[s:s + BLOCK] for s in st])[: len(daily)].mean())
    ci = [float(np.percentile(sims, 2.5)), float(np.percentile(sims, 97.5))]
    warnings = ["regional_context_not_intra_city", "no_ground_station_validation"]
    return computed_obs(spec, hood, ctx, bounds, float(daily.mean()), ci, len(daily), "modeled", [b],
                        tier=spec.tier_max_without_field, warnings=warnings,
                        components={"days": len(daily), "window": [days[0], days[-1]],
                                    "model": b.payload.get("model"),
                                    "who_aqg_annual_ugm3": 5})
