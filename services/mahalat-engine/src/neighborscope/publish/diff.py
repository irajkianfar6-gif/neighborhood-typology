"""گزارش تفاوت دو تحلیل/نسخه (گام ششم: نسخهبندی معنایی و version_diff)."""
from __future__ import annotations


def version_diff(a: dict, b: dict, threshold: float = 15.0) -> dict:
    ra = {r["indicator_id"]: r for r in a["indicators"]}
    rb = {r["indicator_id"]: r for r in b["indicators"]}
    rows, review = [], []
    for iid in sorted(set(ra) | set(rb)):
        x, y = ra.get(iid, {}), rb.get(iid, {})
        sa, sb = x.get("value_standardized"), y.get("value_standardized")
        d = None if sa is None or sb is None else round(sb - sa, 1)
        mv = x.get("method_version") != y.get("method_version")
        st = x.get("status") != y.get("status")
        rows.append({"indicator_id": iid, "std_a": sa, "std_b": sb, "delta": d, "status_a": x.get("status"),
                     "status_b": y.get("status"), "method_changed": mv})
        if (d is not None and abs(d) > threshold) or mv or (st and "computed" in (x.get("status"), y.get("status"))):
            review.append(iid)
    pv = a.get("pipeline_version") != b.get("pipeline_version")
    return {"a": a["analysis_id"], "b": b["analysis_id"], "period_a": a["period"], "period_b": b["period"],
            "pipeline_changed": pv, "rows": rows, "requires_review": bool(review or pv), "review_indicators": review,
            "threshold": threshold}
