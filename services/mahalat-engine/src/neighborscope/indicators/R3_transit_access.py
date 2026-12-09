"""R3: سهم جمعیت در ۵۰۰ متر پیاده شبکهای تا ایستگاه؛ با GTFS فقط ایستگاههای پرتواتر ساعت اوج."""
from __future__ import annotations

from ..core.context import computed_obs, null_obs
from ..spatial.access import access_share
from ..spatial.transit import gtfs_patterns_cached, stop_frequency

SPEC_ID = "R3"
REQUIRES = ["overpass"]
THRESHOLD_M = 500.0


def compute(hood, hexes, spec, bounds, ctx):
    osm_b = ctx.data["overpass"]
    gt = ctx.data.get("gtfs")
    batches, warnings, comp_extra = [osm_b], [], {}
    if gt is not None:
        freq = stop_frequency(gtfs_patterns_cached(gt, ctx.cfg))
        mn = ctx.cfg["gtfs"]["min_departures_per_hour"]
        pts = [{"lon": ll[0], "lat": ll[1]} for s, ll in sorted(gt.payload["stops"].items())
               if ll[0] is not None and freq.get(s, 0.0) >= mn]
        batches.append(gt)
        comp_extra = {"gtfs_frequent_stops": len(pts), "min_departures_per_hour": mn}
        tier = spec.tier_max_without_field + 1
        if not pts:
            return null_obs(spec, hood, ctx, "no_data", "network_model", warnings=["no_frequent_gtfs_stop"])
    else:
        pts = osm_b.payload.select(ctx.cfg["facilities"]["transit_stop"])
        warnings.append("no_service_frequency_gtfs_missing")
        tier = spec.tier_max_without_field
        if not pts:
            return null_obs(spec, hood, ctx, "no_data", "network_model", warnings=["no_transit_stop_poi"])
    thr = THRESHOLD_M / (ctx.cfg["walk"]["speed_kmh"] * 1000 / 60)
    r = access_share(hexes, pts, thr, ctx.cfg, ctx.seed)
    if r["raw"] is None:
        return null_obs(spec, hood, ctx, "insufficient_coverage", "network_model", status="null_quality_block",
                        warnings=r["warnings"])
    return computed_obs(spec, hood, ctx, bounds, r["raw"], r["ci"], r["n"], "network_model", batches,
                        tier=tier, tier_ceiling=2, warnings=r["warnings"] + hexes.warnings + warnings,
                        components=dict(r["components"], **comp_extra))
