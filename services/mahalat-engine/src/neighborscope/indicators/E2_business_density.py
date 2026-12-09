"""E2 (نسخه ۰): تراکم کسب‌وکار فعال OSM داخل مرز محله به ازای هکتار.

پروکسی است: پوشش POI تجاری OSM در ایران ناهمگن است و نسخه پویا (تغییر بین دو دوره) نیاز
به دست‌کم دو برداشت دارد.
"""
from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, null_obs

SPEC_ID = "E2"
REQUIRES = ["overpass"]


def compute(hood, hexes, spec, bounds, ctx):
    osm_b = ctx.data["overpass"]
    pts = osm_b.payload.select(ctx.cfg["facilities"]["business"])
    if not pts:
        return null_obs(spec, hood, ctx, "no_data", "proxy",
                        warnings=["no_business_poi"] + osm_b.quality_flags)
    k = hexes.hex_index([p["lon"] for p in pts], [p["lat"] for p in pts])
    counts = np.zeros(hexes.n_hex)
    np.add.at(counts, k[k >= 0], 1)
    hex_ha = 1.5 * 3 ** 0.5 * hexes.edge_m ** 2 / 1e4
    raw = counts.sum() / (hex_ha * hexes.n_hex)
    ci = None
    warnings = ["osm_business_completeness_unverified", "single_period_static_density"]
    if hexes.n_hex >= ctx.cfg["bootstrap"]["min_units"]:
        rng = np.random.default_rng(ctx.seed)
        B = ctx.cfg["bootstrap"]["n_resamples"]
        sims = counts[rng.integers(0, hexes.n_hex, (B, hexes.n_hex))].sum(axis=1) / (hex_ha * hexes.n_hex)
        ci = [float(np.percentile(sims, 2.5)), float(np.percentile(sims, 97.5))]
    if counts.sum() < 30:
        warnings.append("few_business_records_lt_30")
    return computed_obs(spec, hood, ctx, bounds, float(raw), ci, int(counts.sum()), "proxy", [osm_b],
                        tier=spec.tier_max_without_field, warnings=warnings,
                        components={"business_count_inside": int(counts.sum()),
                                    "area_ha": round(hex_ha * hexes.n_hex, 2)})
