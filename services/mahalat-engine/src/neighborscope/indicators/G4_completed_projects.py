from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import ai_records_for_hood, period_end
from ..core.uncertainty import bootstrap_rows, poisson_ci, wilson

SPEC_ID = "G4"
REQUIRES = ["projects"]


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data[REQUIRES[0]]
    recs = ai_records_for_hood(b.payload["records"], hood, ctx.cfg)
    mn = ctx.cfg["ai_records"]["min_records"]
    warn = ["ai_extracted_human_audit_required", "documents_coverage_unknown"]
    st = [r for r in recs if r.get("status")]
    if len(st) < mn:
        return null_obs(spec, hood, ctx, "too_few_records", "proxy", status="null_quality_block",
                        warnings=warn + [f"records_with_status_{len(st)}_lt_{mn}"])
    k = sum(1 for r in st if r["status"] == "completed")
    return computed_obs(spec, hood, ctx, bounds, k / len(st), wilson(k, len(st)), len(st), "proxy", [b],
                        tier=spec.tier_max_without_field, warnings=warn + ["ci_wilson"],
                        components={"completed": k, "with_status": len(st)})
