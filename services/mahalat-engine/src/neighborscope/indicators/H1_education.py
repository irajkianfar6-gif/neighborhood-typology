from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import points_mask
from ..core.uncertainty import bootstrap_rows

SPEC_ID = "H1"
REQUIRES = ["census"]


def _h1_stat(rows):
    a = sum(r.get("adults_25plus") or 0 for r in rows)
    return None if a <= 0 else sum(r.get("edu_secondary_plus") or 0 for r in rows) / a


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["census"]
    blocks = [r for r in b.payload["blocks"] if r.get("adults_25plus") is not None and r.get("edu_secondary_plus") is not None]
    keep, warn = points_mask(hexes, blocks)
    rows = [r for r, k in zip(blocks, keep) if k]
    if not rows:
        return null_obs(spec, hood, ctx, "no_data", "admin", warnings=["no_census_block_with_education_fields"])
    bs = bootstrap_rows(rows, _h1_stat, ctx.cfg["bootstrap"]["n_resamples"], 5, ctx.seed)
    if bs["value"] is None:
        return null_obs(spec, hood, ctx, "no_data", "admin", warnings=bs["warnings"])
    return computed_obs(spec, hood, ctx, bounds, bs["value"], bs["ci"], len(rows), "admin", [b],
                        tier=spec.tier_max_without_field, warnings=warn + bs["warnings"] + ["ci_block_cluster_bootstrap"],
                        components={"blocks": len(rows)})
