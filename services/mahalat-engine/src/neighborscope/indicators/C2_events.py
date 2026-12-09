from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import ai_records_for_hood, period_end
from ..core.uncertainty import bootstrap_rows, poisson_ci, wilson

SPEC_ID = "C2"
REQUIRES = ["events"]


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data[REQUIRES[0]]
    recs = ai_records_for_hood(b.payload["records"], hood, ctx.cfg)
    mn = ctx.cfg["ai_records"]["min_records"]
    warn = ["ai_extracted_human_audit_required", "documents_coverage_unknown"]
    from datetime import date, timedelta
    from ..connectors.uploads import parse_date
    end = period_end(ctx.period)
    start = end - timedelta(days=int(30.44 * ctx.cfg["ai_records"]["window_months"]))
    dated = []
    for r in recs:
        d = parse_date(r.get("event_date"))
        if d is not None and start <= d <= end:
            dated.append(r)
    if len(recs) < mn:
        return null_obs(spec, hood, ctx, "too_few_records", "proxy", status="null_quality_block",
                        warnings=warn + [f"matched_events_{len(recs)}_lt_{mn}"])
    c = len({(r.get("event_title") or r["evidence_span"])[:80] for r in dated})
    return computed_obs(spec, hood, ctx, bounds, float(c), poisson_ci(float(c)), len(recs), "proxy", [b],
                        tier=spec.tier_max_without_field, warnings=warn + ["ci_poisson_count"],
                        components={"events_in_window": c, "window": [start.isoformat(), end.isoformat()]})
