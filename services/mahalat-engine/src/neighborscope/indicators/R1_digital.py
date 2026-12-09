from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.uncertainty import bootstrap_mean

SPEC_ID = "R1"
REQUIRES = ["ookla"]


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["ookla"]
    tiles = [t for t in b.payload.get("tiles", []) if t.get("tests") and t.get("avg_d_kbps") is not None]
    if not tiles:
        return null_obs(spec, hood, ctx, "no_data", "proxy", warnings=["no_ookla_tiles_in_area"])
    x, y = hexes.proj.fwd([t["lon"] for t in tiles], [t["lat"] for t in tiles])
    d = np.hypot(x[:, None] - hexes.hex_x[None, :], y[:, None] - hexes.hex_y[None, :])
    near = d.min(axis=1) <= 400
    sel = [t for t, k in zip(tiles, near) if k]
    if not sel:
        return null_obs(spec, hood, ctx, "insufficient_coverage", "proxy", status="null_quality_block",
                        warnings=["no_ookla_tile_within_400m"])
    v = np.asarray([t["avg_d_kbps"] / 1000.0 for t in sel])
    wts = np.asarray([float(t["tests"]) for t in sel])
    bs = bootstrap_mean(v, weights=wts, n_resamples=ctx.cfg["bootstrap"]["n_resamples"], min_units=3, seed=ctx.seed)
    nearest = d[near].argmin(axis=0) if near.any() else None
    hv = [round(float(v[j]), 2) for j in nearest] if nearest is not None else None
    return computed_obs(spec, hood, ctx, bounds, float(np.average(v, weights=wts)), bs["ci"], int(wts.sum()), "proxy", [b],
                        tier=spec.tier_max_without_field, warnings=bs["warnings"] + ["speedtest_users_not_representative"],
                        components={"tiles": len(sel), "tests": int(wts.sum()), "kind": b.payload.get("kind"),
                                    "year": b.payload.get("year"), "quarter": b.payload.get("quarter"),
                                    "hex_values": hv, "hex_score": None if hv is None else hex_scores(hv, bounds, spec.direction)})
