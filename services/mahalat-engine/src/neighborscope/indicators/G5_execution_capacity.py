from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import ai_records_for_hood, period_end
from ..core.uncertainty import bootstrap_rows, poisson_ci, wilson

SPEC_ID = "G5"
REQUIRES = ["projects"]


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data[REQUIRES[0]]
    recs = ai_records_for_hood(b.payload["records"], hood, ctx.cfg)
    mn = ctx.cfg["ai_records"]["min_records"]
    warn = ["ai_extracted_human_audit_required", "documents_coverage_unknown"]
    rows = [r for r in recs if r.get("status") == "in_progress" and r.get("physical_progress_pct") is not None]
    if len(rows) < mn:
        return null_obs(spec, hood, ctx, "too_few_records", "proxy", status="null_quality_block",
                        warnings=warn + [f"in_progress_with_progress_{len(rows)}_lt_{mn}"])
    bs = bootstrap_rows(rows, lambda rs: float(np.mean([r["physical_progress_pct"] for r in rs])) / 100.0,
                        ctx.cfg["bootstrap"]["n_resamples"], 5, ctx.seed)
    return computed_obs(spec, hood, ctx, bounds, bs["value"], bs["ci"], len(rows), "proxy", [b],
                        tier=spec.tier_max_without_field, warnings=warn + bs["warnings"],
                        components={"in_progress_projects": len(rows)})
