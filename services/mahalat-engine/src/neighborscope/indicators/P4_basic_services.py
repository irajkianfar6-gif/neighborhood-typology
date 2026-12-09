"""P4: میانگین وزنی جمعیتی سهم ۵ خدمت پایه در ۱۵ دقیقه پیاده (خواربار، نانوایی، داروخانه، درمان، بانک)."""
from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, null_obs
from ..core.uncertainty import bootstrap_mean

SPEC_ID = "P4"
REQUIRES = ["overpass"]
SERVICES = ["grocery", "bakery", "pharmacy", "health", "bank"]
THRESHOLD_MIN = 15


def compute(hood, hexes, spec, bounds, ctx):
    osm_b = ctx.data["overpass"]
    per_service, counts, missing = [], {}, []
    for s in SERVICES:
        pts = osm_b.payload.select(ctx.cfg["facilities"][s])
        counts[s] = len(pts)
        if not pts:
            missing.append(s)
        m = hexes.walk_minutes_to(pts, cutoff_min=30)
        per_service.append((m <= THRESHOLD_MIN).astype(float))
    if len(missing) == len(SERVICES):
        return null_obs(spec, hood, ctx, "no_data", "network_model",
                        warnings=["no_basic_service_poi"] + osm_b.quality_flags)
    score = np.mean(np.vstack(per_service), axis=0)          # ۰ تا ۱ برای هر هگز
    w = np.asarray(hexes.pop_w, dtype=float)
    bs = bootstrap_mean(score, weights=w, n_resamples=ctx.cfg["bootstrap"]["n_resamples"],
                        min_units=ctx.cfg["bootstrap"]["min_units"], seed=ctx.seed)
    warnings = bs["warnings"] + hexes.warnings + ["osm_service_completeness_unverified"]
    warnings += [f"service_absent_in_osm_{s}" for s in missing]
    tier = spec.tier_max_without_field - (1 if missing else 0)
    comp = {"facility_counts": counts,
            "share_by_service": {s: round(float(np.average(v, weights=w)), 4)
                                 for s, v in zip(SERVICES, per_service)}}
    return computed_obs(spec, hood, ctx, bounds, float(np.average(score, weights=w)), bs["ci"],
                        bs["n"], "network_model", [osm_b], tier=tier, warnings=warnings,
                        components=comp)
