from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import points_mask
from ..core.uncertainty import bootstrap_rows

SPEC_ID = "C3"
REQUIRES = ["census"]


def _c3_stat(rows):
    keys = sorted({k for r in rows for k in r if k.startswith("div_")})
    tot = [sum(r.get(k) or 0 for r in rows) for k in keys]
    s = sum(tot)
    return None if s <= 0 else 1.0 - sum((t / s) ** 2 for t in tot)


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["census"]
    blocks = [r for r in b.payload["blocks"] if any(k.startswith("div_") for k in r)]
    keep, warn = points_mask(hexes, blocks)
    rows = [r for r, k in zip(blocks, keep) if k]
    if not rows:
        return null_obs(spec, hood, ctx, "no_data", "admin", warnings=["no_div_columns_in_census"])
    bs = bootstrap_rows(rows, _c3_stat, ctx.cfg["bootstrap"]["n_resamples"], 5, ctx.seed)
    if bs["value"] is None:
        return null_obs(spec, hood, ctx, "no_data", "admin", warnings=bs["warnings"])
    return computed_obs(spec, hood, ctx, bounds, bs["value"], bs["ci"], len(rows), "admin", [b],
                        tier=spec.tier_max_without_field, warnings=warn + bs["warnings"],
                        components={"categories": sorted({k for r in rows for k in r if k.startswith("div_")})})
