from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.uncertainty import bootstrap_mean

SPEC_ID = "N3"
REQUIRES = ["landsat"]
MIN_HEX_COVERAGE = 0.9


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["landsat"]
    p = b.payload
    if p.get("n_scenes", 0) < ctx.cfg["landsat"]["min_valid_scenes"]:
        return null_obs(spec, hood, ctx, "insufficient_cloud_free_scenes", "remote_sensing", status="null_quality_block")
    lon = np.asarray(p["lon"], dtype=float)
    lat = np.asarray(p["lat"], dtype=float)
    v = np.asarray([np.nan if x is None else x for x in p["lst"]], dtype=float)
    ok = np.isfinite(v)
    inside = hexes.inside(lon, lat)
    ring = v[ok & ~inside]
    if len(ring) < 100:
        return null_obs(spec, hood, ctx, "insufficient_coverage", "remote_sensing", status="null_quality_block",
                        warnings=["ring_pixels_lt_100"])
    ring_mean = float(np.mean(ring))
    k = hexes.hex_index(lon[ok & inside], lat[ok & inside])
    acc = {}
    for kk, val in zip(k, v[ok & inside]):
        if kk >= 0:
            acc.setdefault(int(kk), []).append(val)
    hv = np.full(hexes.n_hex, np.nan)
    for kk, vals in acc.items():
        hv[kk] = float(np.median(vals)) - ring_mean
    cov = float(np.mean(np.isfinite(hv)))
    if cov < MIN_HEX_COVERAGE:
        return null_obs(spec, hood, ctx, "incomplete_spatial_coverage", "remote_sensing", status="null_quality_block",
                        warnings=[f"hex_coverage_{cov:.2f}"])
    bs = bootstrap_mean(hv, weights=hexes.pop_w, n_resamples=ctx.cfg["bootstrap"]["n_resamples"],
                        min_units=ctx.cfg["bootstrap"]["min_units"], seed=ctx.seed)
    hl = [None if not np.isfinite(x) else round(float(x), 2) for x in hv]
    return computed_obs(spec, hood, ctx, bounds, bs["mean"], bs["ci"], bs["n"], "remote_sensing", [b],
                        tier=spec.tier_max_without_field,
                        warnings=bs["warnings"] + ["lst_surface_not_air_temperature"],
                        components={"ring_mean_lst_c": round(ring_mean, 2), "hex_coverage": round(cov, 3),
                                    "n_scenes": p.get("n_scenes"), "hex_values": hl,
                                    "hex_score": hex_scores(hl, bounds, spec.direction)})
