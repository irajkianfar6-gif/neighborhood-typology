"""C4: سهم جمعیت (وزن هگز) در 15 دقیقه پیاده شبکه‌ای تا نزدیک‌ترین «cultural»."""
from __future__ import annotations

from ..core.context import computed_obs, null_obs
from ..spatial.access import access_share

SPEC_ID = "C4"
REQUIRES = ["overpass"]
THRESHOLD_MIN = 15


def compute(hood, hexes, spec, bounds, ctx):
    osm_b = ctx.data["overpass"]
    pts = osm_b.payload.select(ctx.cfg["facilities"]["cultural"])
    if not pts:
        return null_obs(spec, hood, ctx, "no_data", "network_model",
                        warnings=["no_cultural_poi_in_buffer"] + osm_b.quality_flags)
    r = access_share(hexes, pts, THRESHOLD_MIN, ctx.cfg, ctx.seed)
    if r["raw"] is None:
        return null_obs(spec, hood, ctx, "insufficient_coverage", "network_model",
                        status="null_quality_block", warnings=r["warnings"])
    warnings = r["warnings"] + hexes.warnings + ['osm_cultural_poi_completeness_unverified']
    tier = spec.tier_max_without_field
    if "population_uniform_fallback" in hexes.warnings:
        tier -= 1
    return computed_obs(spec, hood, ctx, bounds, r["raw"], r["ci"], r["n"], "network_model", [osm_b],
                        tier=tier, warnings=warnings, components=r["components"])
