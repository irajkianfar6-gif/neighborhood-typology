"""N1: میانه NDVI فصل رشد Sentinel-2 در هر هگز؛ مقدار محله = میانگین هگزها (وزن مساحت برابر)."""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.uncertainty import bootstrap_mean

SPEC_ID = "N1"
REQUIRES = ["sentinel"]
MIN_HEX_COVERAGE = 0.90


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["sentinel"]
    p = b.payload
    min_sc = ctx.cfg["sentinel"]["min_valid_scenes"]
    if p.get("n_scenes", 0) < min_sc:
        return null_obs(spec, hood, ctx, "insufficient_cloud_free_scenes", "remote_sensing",
                        status="null_quality_block", warnings=[f"scenes_{p.get('n_scenes', 0)}"])
    lon = np.asarray(p["lon"], dtype=float)
    lat = np.asarray(p["lat"], dtype=float)
    nd = np.asarray([np.nan if v is None else v for v in p["ndvi"]], dtype=float)
    vs = np.asarray(p["valid_scenes"])
    ok = np.isfinite(nd) & (vs >= min_sc)
    k = hexes.hex_index(lon[ok], lat[ok])
    bucket = defaultdict(list)
    for kk, v in zip(k, nd[ok]):
        if kk >= 0:
            bucket[int(kk)].append(v)
    hex_vals = np.full(hexes.n_hex, np.nan)
    for kk, vals in bucket.items():
        hex_vals[kk] = float(np.median(vals))
    cov = float(np.mean(np.isfinite(hex_vals)))
    if cov < MIN_HEX_COVERAGE:
        return null_obs(spec, hood, ctx, "incomplete_spatial_coverage", "remote_sensing",
                        status="null_quality_block", warnings=[f"hex_coverage_{cov:.2f}"])
    bs = bootstrap_mean(hex_vals, n_resamples=ctx.cfg["bootstrap"]["n_resamples"],
                        min_units=ctx.cfg["bootstrap"]["min_units"], seed=ctx.seed)
    warnings = bs["warnings"] + ["ndvi_sees_vegetation_not_public_green_quality"]
    return computed_obs(spec, hood, ctx, bounds, bs["mean"], bs["ci"], bs["n"], "remote_sensing", [b],
                        tier=spec.tier_max_without_field, warnings=warnings,
                        components={"hex_coverage": round(cov, 3), "n_scenes": p.get("n_scenes"),
                                    "tile": p.get("tile"), "year": p.get("year"),
                                    "hex_values": [None if not np.isfinite(x) else round(float(x), 4) for x in hex_vals],
                                    "hex_score": hex_scores([None if not np.isfinite(x) else float(x) for x in hex_vals],
                                                            bounds, spec.direction)})
