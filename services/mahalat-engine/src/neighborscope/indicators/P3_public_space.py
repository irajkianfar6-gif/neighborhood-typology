"""P3: سهم جمعیت در ۴۰۰ متر پیاده شبکهای تا لبه پارک/بوستان/زمین بازی/میدان (رأسهای چندضلعی = ورودی ممکن)."""
from __future__ import annotations

from ..core.context import computed_obs, null_obs
from ..spatial.access import access_share

SPEC_ID = "P3"
REQUIRES = ["overpass"]


def compute(hood, hexes, spec, bounds, ctx):
    osm_b = ctx.data["overpass"]
    osm = osm_b.payload
    pc = ctx.cfg["public_space"]
    pts = []
    for wy in osm.ways:
        t = wy["tags"]
        if t.get("leisure") in pc["leisure"] or t.get("place") in pc["place"]:
            for lon, lat in osm.way_coords(wy):
                pts.append({"lon": float(lon), "lat": float(lat)})
    for p in osm.pois:
        if p["id"].startswith("n") and p["tags"].get("leisure") in pc["leisure"]:
            pts.append(p)
    if not pts:
        return null_obs(spec, hood, ctx, "no_data", "network_model", warnings=["no_public_space_in_osm"])
    thr = pc["threshold_m"] / (ctx.cfg["walk"]["speed_kmh"] * 1000 / 60)
    r = access_share(hexes, pts, thr, ctx.cfg, ctx.seed)
    if r["raw"] is None:
        return null_obs(spec, hood, ctx, "insufficient_coverage", "network_model", status="null_quality_block",
                        warnings=r["warnings"])
    return computed_obs(spec, hood, ctx, bounds, r["raw"], r["ci"], r["n"], "network_model", [osm_b],
                        tier=spec.tier_max_without_field,
                        warnings=r["warnings"] + hexes.warnings + ["osm_park_completeness_unverified",
                                                                   "access_not_quality_or_use"],
                        components=r["components"])
