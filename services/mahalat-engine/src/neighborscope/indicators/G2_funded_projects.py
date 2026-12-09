from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import ai_records_for_hood, period_end
from ..core.uncertainty import bootstrap_rows, poisson_ci, wilson

SPEC_ID = "G2"
REQUIRES = ["projects"]


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data[REQUIRES[0]]
    recs = ai_records_for_hood(b.payload["records"], hood, ctx.cfg)
    mn = ctx.cfg["ai_records"]["min_records"]
    warn = ["ai_extracted_human_audit_required", "documents_coverage_unknown"]
    seen = {}
    for r in recs:
        if r.get("budget_rial") is not None and r.get("status") in ("approved", "in_progress", "completed"):
            seen.setdefault((r.get("project_title") or r["evidence_span"])[:80], r)
    c = len(seen)
    if len(recs) < mn:
        return null_obs(spec, hood, ctx, "too_few_records", "proxy", status="null_quality_block",
                        warnings=warn + [f"matched_records_{len(recs)}_lt_{mn}"])
    tot = sum(r["budget_rial"] for r in seen.values())
    return computed_obs(spec, hood, ctx, bounds, float(c), poisson_ci(float(c)), len(recs), "proxy", [b],
                        tier=spec.tier_max_without_field, warnings=warn + ["ci_poisson_count", "no_per_capita_budget_split"],
                        components={"funded_projects": c, "documented_budget_rial": tot, "matched_records": len(recs)})
