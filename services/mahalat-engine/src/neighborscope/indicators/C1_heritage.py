from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, hex_scores, null_obs
from ..core.uncertainty import poisson_ci
from ..spatial.geo import polygons_area

SPEC_ID = "C1"
REQUIRES = ["overpass"]
RING_M = 300.0


def compute(hood, hexes, spec, bounds, ctx):
    osm_b = ctx.data["overpass"]
    pts = osm_b.payload.select(ctx.cfg["facilities"]["heritage"])
    per = 0.0
    for rings in hexes.polys_xy:
        r = rings[0]
        per += float(np.sum(np.hypot(np.diff(r[:, 0]), np.diff(r[:, 1]))))
    area_km2 = (polygons_area(hexes.polys_xy) + per * RING_M + np.pi * RING_M ** 2) / 1e6
    c = 0
    if pts:
        x, y = hexes.proj.fwd([p["lon"] for p in pts], [p["lat"] for p in pts])
        d = np.min(np.hypot(x[:, None] - hexes.hex_x[None, :], y[:, None] - hexes.hex_y[None, :]), axis=1)
        inside = hexes.inside([p["lon"] for p in pts], [p["lat"] for p in pts])
        c = int(np.sum(inside | (d <= RING_M + hexes.edge_m)))
    if c == 0:
        return null_obs(spec, hood, ctx, "no_data", "proxy",
                        warnings=["no_heritage_feature_in_osm_absence_not_proven"])
    lo, hi = poisson_ci(float(c))
    return computed_obs(spec, hood, ctx, bounds, c / area_km2, [lo / area_km2, hi / area_km2], c, "proxy", [osm_b],
                        tier=spec.tier_max_without_field,
                        warnings=["osm_heritage_completeness_unverified", "ci_poisson_count",
                                  "registered_heritage_list_not_integrated"],
                        components={"heritage_count": c, "area_km2_with_ring": round(area_km2, 3)})
