from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import complaints_in_hood, days_between
from ..core.uncertainty import bootstrap_rows

SPEC_ID = "N5"
REQUIRES = ["complaints"]


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["complaints"]
    kws = ctx.cfg["complaints"]["categories"]["waste_water"]
    sla = ctx.cfg["complaints"]["sla_days"]
    rows = [r for r in b.payload["complaints"] if r["created"] and any(k in (r["category"] or "") for k in kws)]
    rows, warn = complaints_in_hood(rows, hexes)
    if len(rows) < 20:
        return null_obs(spec, hood, ctx, "too_few_records", "admin", status="null_quality_block",
                        warnings=[f"waste_water_complaints_{len(rows)}_lt_20"])

    def stat(rs):
        ok = [r for r in rs if r["closed"] and days_between(r["created"], r["closed"]) <= sla]
        return len(ok) / len(rs) if rs else None

    bs = bootstrap_rows(rows, stat, ctx.cfg["bootstrap"]["n_resamples"], 5, ctx.seed)
    return computed_obs(spec, hood, ctx, bounds, bs["value"], bs["ci"], len(rows), "admin", [b],
                        tier=spec.tier_max_without_field, warnings=warn + bs["warnings"],
                        components={"sla_days": sla, "records": len(rows)})
