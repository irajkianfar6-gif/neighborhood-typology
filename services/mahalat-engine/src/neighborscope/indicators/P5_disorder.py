from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.records import audit_hex_values
from ..core.uncertainty import bootstrap_mean

SPEC_ID = "P5"
REQUIRES = ["street_audit"]


def _score(r):
    parts = [None if r.get("litter") is None else r["litter"] / 3.0, r.get("graffiti"),
             r.get("vacant_or_derelict"), r.get("sidewalk_obstructed")]
    parts = [float(p) for p in parts if p is not None]
    return float(np.mean(parts)) if len(parts) >= 2 else None


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["street_audit"]
    hv, n_img, cov = audit_hex_values(hexes, b.payload["records"], _score, ctx.cfg)
    mc = ctx.cfg["street_audit"]["min_hex_coverage"]
    if cov < mc:
        return null_obs(spec, hood, ctx, "insufficient_coverage", "proxy", status="null_quality_block",
                        warnings=[f"street_imagery_hex_coverage_{cov:.2f}_lt_{mc}"])
    w = np.where(np.isfinite(hv), hexes.pop_w, 0.0)
    bs = bootstrap_mean(np.where(np.isfinite(hv), hv, np.nan), weights=hexes.pop_w,
                        n_resamples=ctx.cfg["bootstrap"]["n_resamples"], min_units=ctx.cfg["bootstrap"]["min_units"],
                        seed=ctx.seed)
    raw = float(np.nansum(hv * w) / w.sum()) if w.sum() > 0 else bs["mean"]
    hl = [None if not np.isfinite(x) else round(float(x), 3) for x in hv]
    return computed_obs(spec, hood, ctx, bounds, raw, bs["ci"], n_img, "proxy", [b],
                        tier=spec.tier_max_without_field,
                        warnings=bs["warnings"] + ['vision_model_audit_sample_required'] + (["uncovered_hexes_excluded"] if cov < 1 else []),
                        components={"images": n_img, "hex_coverage": round(cov, 3), "hex_values": hl,
                                    "hex_score": hex_scores(hl, bounds, spec.direction)})
