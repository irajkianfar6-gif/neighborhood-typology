from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import complaints_in_hood, days_between
from ..core.uncertainty import bootstrap_rows

SPEC_ID = "G1"
REQUIRES = ["complaints"]


def _g1_stat(rows):
    if not rows:
        return None
    closed = [r for r in rows if r["closed"]]
    rate = len(closed) / len(rows)
    if not closed:
        return 0.5 * rate
    med = float(np.median([max(0, days_between(r["created"], r["closed"])) for r in closed]))
    return 0.5 * rate + 0.5 * (1 - min(med / 30.0, 1.0))


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["complaints"]
    rows, warn = complaints_in_hood([r for r in b.payload["complaints"] if r["created"]], hexes)
    mn = ctx.cfg["complaints"]["min_records"]
    if len(rows) < mn:
        return null_obs(spec, hood, ctx, "too_few_records", "admin", status="null_quality_block",
                        warnings=[f"complaints_{len(rows)}_lt_{mn}"])
    bs = bootstrap_rows(rows, _g1_stat, ctx.cfg["bootstrap"]["n_resamples"], 5, ctx.seed)
    closed = [r for r in rows if r["closed"]]
    return computed_obs(spec, hood, ctx, bounds, bs["value"], bs["ci"], len(rows), "admin", [b],
                        tier=spec.tier_max_without_field, warnings=warn + bs["warnings"],
                        components={"closure_rate": round(len(closed) / len(rows), 3),
                                    "median_days": None if not closed else float(np.median(
                                        [days_between(r["created"], r["closed"]) for r in closed]))})
