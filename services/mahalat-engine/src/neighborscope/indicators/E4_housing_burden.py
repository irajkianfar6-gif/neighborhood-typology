from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import listings_per_m2
from ..core.uncertainty import bootstrap_stat

SPEC_ID = "E4"
REQUIRES = ["listings"]


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["listings"]
    hc = ctx.cfg["housing"]
    inc = (ctx.cfg.get("income") or {}).get("monthly_toman")
    if not inc:
        return null_obs(spec, hood, ctx, "income_proxy_missing", "proxy",
                        warnings=["set_config_income_monthly_toman_with_defensible_source"])
    v, warn = listings_per_m2(b.payload["listings"], hexes, hood, ctx.cfg)
    if len(v) == 0:
        return null_obs(spec, hood, ctx, "no_data", "proxy", warnings=["no_listing_inside_boundary"])
    unit = hc["standard_unit_m2"]
    bs = bootstrap_stat(v, lambda a: float(np.median(a)) * unit / inc, ctx.cfg["bootstrap"]["n_resamples"],
                        ctx.cfg["bootstrap"]["min_units"], ctx.seed)
    if len(v) < hc["min_listings"]:
        warn.append(f"few_listings_lt_{hc['min_listings']}")
    return computed_obs(spec, hood, ctx, bounds, bs["value"], bs["ci"], len(v), "proxy", [b],
                        tier=spec.tier_max_without_field,
                        warnings=warn + bs["warnings"] + ["income_proxy_" + str((ctx.cfg.get("income") or {}).get("source"))],
                        components={"median_rent_equiv_per_m2": round(float(np.median(v)), 1), "standard_unit_m2": unit,
                                    "deposit_to_rent_monthly": hc["deposit_to_rent_monthly"], "income_monthly_toman": inc})
