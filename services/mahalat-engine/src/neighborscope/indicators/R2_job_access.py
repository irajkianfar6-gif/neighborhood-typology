from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.uncertainty import bootstrap_mean
from ..spatial.transit import gtfs_patterns_cached, one_seat_reach

SPEC_ID = "R2"
REQUIRES = ["overpass_jobs"]


def compute(hood, hexes, spec, bounds, ctx):
    jb = ctx.data["overpass_jobs"]
    pts = jb.payload.get("points") or []
    if not pts:
        return null_obs(spec, hood, ctx, "no_data", "modeled", warnings=["no_job_poi"])
    cfg = ctx.cfg
    jc = cfg["jobs"]
    mpm = cfg["walk"]["speed_kmh"] * 1000 / 60.0
    det = cfg["walk"]["detour_factor"]
    a = np.asarray(pts, dtype=float)
    jx, jy = hexes.proj.fwd(a[:, 0], a[:, 1])
    g = float(jc["grid_m"])
    cells = {}
    for x, y, wt in zip(jx, jy, a[:, 2]):
        key = (int(np.floor(x / g)), int(np.floor(y / g)))
        c = cells.setdefault(key, [0.0, 0.0, 0.0])
        c[0] += x * wt
        c[1] += y * wt
        c[2] += wt
    cw = np.asarray([c[2] for c in cells.values()])
    cx = np.asarray([c[0] for c in cells.values()]) / cw
    cy = np.asarray([c[1] for c in cells.values()]) / cw
    budget = jc["budget_min"] * 60.0
    gt = ctx.data.get("gtfs")
    batches, warnings = [jb], ["jobs_outside_fetch_radius_not_counted", "job_poi_weighted_proxy"]
    if gt is not None:
        pats = gtfs_patterns_cached(gt, cfg)
        sids = [s for s, ll in gt.payload["stops"].items() if ll[0] is not None]
        sx, sy = hexes.proj.fwd([gt.payload["stops"][s][0] for s in sids], [gt.payload["stops"][s][1] for s in sids])
        sidx = {s: i for i, s in enumerate(sids)}
        batches.append(gt)
        flag = "network_model"
    else:
        warnings.append("walk_only_no_gtfs")
        flag = "modeled"
    vals = np.zeros(hexes.n_hex)
    for i in range(hexes.n_hex):
        hx, hy = hexes.hex_x[i], hexes.hex_y[i]
        reach = np.hypot(cx - hx, cy - hy) * det / mpm * 60.0 <= budget
        if gt is not None:
            acc = np.hypot(sx - hx, sy - hy) * det / mpm * 60.0
            ok = np.where(acc <= jc["access_walk_max_min"] * 60.0)[0]
            r = one_seat_reach(pats, {sids[j]: float(acc[j]) for j in ok}, budget, cfg["gtfs"]["max_wait_s"])
            for st, t in r.items():
                j = sidx.get(st)
                if j is None:
                    continue
                rem = budget - t
                if rem > 0:
                    reach |= np.hypot(cx - sx[j], cy - sy[j]) * det / mpm * 60.0 <= rem
        vals[i] = float(cw[reach].sum())
    bs = bootstrap_mean(vals, weights=hexes.pop_w, n_resamples=cfg["bootstrap"]["n_resamples"],
                        min_units=cfg["bootstrap"]["min_units"], seed=ctx.seed)
    hv = [round(float(v), 1) for v in vals]
    return computed_obs(spec, hood, ctx, bounds, float(np.average(vals, weights=hexes.pop_w)), bs["ci"], bs["n"], flag,
                        batches, tier=spec.tier_max_without_field - (0 if gt is not None else 1),
                        warnings=bs["warnings"] + warnings,
                        components={"job_cells": len(cw), "total_job_weight_in_radius": round(float(cw.sum()), 1),
                                    "hex_values": hv, "hex_score": hex_scores(hv, bounds, spec.direction)})
