from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import listings_per_m2
from ..core.uncertainty import bootstrap_stat

SPEC_ID = "E1"
REQUIRES = ["listings"]


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["listings"]
    v, warn = listings_per_m2(b.payload["listings"], hexes, hood, ctx.cfg)
    if len(v) == 0:
        return null_obs(spec, hood, ctx, "no_data", "proxy", warnings=["no_listing_inside_boundary"])
    bs = bootstrap_stat(v, lambda a: float(np.median(a)), ctx.cfg["bootstrap"]["n_resamples"],
                        ctx.cfg["bootstrap"]["min_units"], ctx.seed)
    return computed_obs(spec, hood, ctx, bounds, bs["value"], bs["ci"], len(v), "proxy", [b],
                        tier=spec.tier_max_without_field,
                        warnings=warn + bs["warnings"] + ["single_component_proxy_nightlights_not_integrated"],
                        components={"listings": len(v)})
