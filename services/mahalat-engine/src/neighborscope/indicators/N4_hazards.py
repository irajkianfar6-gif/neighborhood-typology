from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.uncertainty import bootstrap_mean
from ..spatial.geo import geojson_polygons, points_in_polygons, polygons_to_xy

SPEC_ID = "N4"
REQUIRES = ["hazards"]


def compute(hood, hexes, spec, bounds, ctx):
    b = ctx.data["hazards"]
    wts = ctx.cfg["hazards"]["weights"]
    exp = np.zeros(hexes.n_hex)
    types = {}
    for f in b.payload["features"]:
        pr = f.get("properties") or {}
        hz = str(pr.get("hazard", "other")).lower()
        sev = float(pr.get("severity", 1.0)) * float(wts.get(hz, wts.get("other", 0.7)))
        pxy = polygons_to_xy(geojson_polygons(f), hexes.proj)
        m = points_in_polygons(hexes.hex_x, hexes.hex_y, pxy)
        exp = np.where(m, np.maximum(exp, min(1.0, sev)), exp)
        types[hz] = types.get(hz, 0) + int(m.sum())
    bs = bootstrap_mean(exp, weights=hexes.pop_w, n_resamples=ctx.cfg["bootstrap"]["n_resamples"],
                        min_units=ctx.cfg["bootstrap"]["min_units"], seed=ctx.seed)
    hv = [round(float(x), 3) for x in exp]
    return computed_obs(spec, hood, ctx, bounds, float(np.average(exp, weights=hexes.pop_w)), bs["ci"], bs["n"], "admin",
                        [b], tier=spec.tier_max_without_field,
                        warnings=bs["warnings"] + ["hazard_layers_as_supplied_check_currency"],
                        components={"hexes_exposed_by_type": types, "hex_values": hv,
                                    "hex_score": hex_scores(hv, bounds, spec.direction)})
