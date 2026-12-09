"""P2 پیاده‌پذیری = ۰٫۴۰ اتصال + ۰٫۲۵ پیوستگی پیاده‌رو + ۰٫۲۰ ایمنی تقاطع + ۰٫۱۵ سایه/آسایش.

مؤلفه سایه/آسایش نیازمند بینایی ماشین روی تصویر خیابان است و در فاز ۰ null است؛ ترکیب روی
مؤلفه‌های موجود نرمال می‌شود، پرچم partial_method_missing می‌خورد و سطح اتکا یک پله کم می‌شود.
بازه اطمینان: بوت‌استرپ هگزها و بازمحاسبه برآوردگر نسبتی کل محله.
"""
from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, null_obs
from ..spatial.network import FOOT_ONLY, MAIN_ROADS, ROAD_CLASSES

SPEC_ID = "P2"
REQUIRES = ["overpass"]
WEIGHTS = {"connectivity": 0.40, "sidewalk": 0.25, "crossing": 0.20, "shade": 0.15}
CONN_LO, CONN_HI = 30.0, 250.0          # تقاطع در کیلومترمربع
CROSS_HI = 6.0                           # گذرگاه به ازای هر کیلومتر معبر اصلی
SIDEWALK_YES = {"both", "left", "right", "separate", "yes"}


def _clip(v):
    return float(min(1.0, max(0.0, v)))


def _hex_tallies(hexes, osm):
    n = hexes.n_hex
    inter = np.zeros(n)
    road_len = np.zeros(n)
    sw_tagged = np.zeros(n)
    sw_yes = np.zeros(n)
    main_len = np.zeros(n)
    cross = np.zeros(n)
    G = hexes.G
    deg_nodes = [u for u in G.nodes if G.degree(u) >= 3]
    if deg_nodes:
        xy = np.asarray([(G.nodes[u]["x"], G.nodes[u]["y"]) for u in deg_nodes])
        lon, lat = hexes.proj.inv(xy[:, 0], xy[:, 1])
        k = hexes.hex_index(lon, lat)
        np.add.at(inter, k[k >= 0], 1)
    way_tags = {wy["id"]: wy["tags"] for wy in osm.ways}
    mids, lens, attrs = [], [], []
    for u, v, d in G.edges(data=True):
        mids.append(((G.nodes[u]["x"] + G.nodes[v]["x"]) / 2, (G.nodes[u]["y"] + G.nodes[v]["y"]) / 2))
        lens.append(d["length"])
        attrs.append(way_tags.get(d.get("way"), {}))
    if mids:
        mx = np.asarray(mids)
        lon, lat = hexes.proj.inv(mx[:, 0], mx[:, 1])
        k = hexes.hex_index(lon, lat)
        for i, kk in enumerate(k):
            if kk < 0:
                continue
            t = attrs[i]
            hw = t.get("highway")
            L = lens[i] / 1000.0
            if hw in FOOT_ONLY:
                road_len[kk] += L
                sw_tagged[kk] += L
                sw_yes[kk] += L
            elif hw in ROAD_CLASSES:
                road_len[kk] += L
                sw = t.get("sidewalk") or t.get("sidewalk:both")
                if sw is not None or "sidewalk:left" in t or "sidewalk:right" in t:
                    sw_tagged[kk] += L
                    if sw in SIDEWALK_YES or t.get("sidewalk:left") == "yes" or t.get("sidewalk:right") == "yes":
                        sw_yes[kk] += L
            if hw in MAIN_ROADS:
                main_len[kk] += L
    cn = [nid for nid, t in osm.node_tags.items()
          if t.get("highway") == "crossing" or "crossing" in t]
    if cn:
        a = np.asarray([osm.nodes[c] for c in cn])
        k = hexes.hex_index(a[:, 0], a[:, 1])
        np.add.at(cross, k[k >= 0], 1)
    return inter, road_len, sw_tagged, sw_yes, main_len, cross


def _composite(idx, T, hex_km2, shade=None):
    inter, road_len, sw_tagged, sw_yes, main_len, cross = (t[idx].sum() for t in T)
    area = hex_km2 * len(idx)
    comps = {"connectivity": _clip((inter / area - CONN_LO) / (CONN_HI - CONN_LO)),
             "sidewalk": None, "crossing": None, "shade": shade}
    if road_len > 0 and sw_tagged / road_len >= 0.20:
        comps["sidewalk"] = _clip(sw_yes / sw_tagged)
    if main_len >= 0.3:
        comps["crossing"] = _clip((cross / main_len) / CROSS_HI)
    avail = {k: v for k, v in comps.items() if v is not None}
    wsum = sum(WEIGHTS[k] for k in avail)
    val = sum(WEIGHTS[k] * v for k, v in avail.items()) / wsum
    return val, comps, {"intersections_per_km2": round(inter / area, 1),
                        "sidewalk_tag_coverage": None if road_len == 0 else round(sw_tagged / road_len, 3),
                        "crossings_per_main_km": None if main_len == 0 else round(cross / main_len, 2)}


def compute(hood, hexes, spec, bounds, ctx):
    osm_b = ctx.data["overpass"]
    if hexes.G is None or hexes.G.number_of_nodes() == 0:
        return null_obs(spec, hood, ctx, "no_data", "network_model", warnings=["walk_network_empty"])
    T = _hex_tallies(hexes, osm_b.payload)
    hex_km2 = 1.5 * 3 ** 0.5 * hexes.edge_m ** 2 / 1e6
    allidx = np.arange(hexes.n_hex)
    shade, batches = None, [osm_b]
    sa = ctx.data.get("street_audit")
    if sa is not None:
        from ..core.records import audit_hex_values
        hv, _, cov = audit_hex_values(hexes, sa.payload["records"],
                                      lambda r: None if r.get("tree_shade") is None else r["tree_shade"] / 3.0, ctx.cfg)
        if cov >= ctx.cfg["street_audit"]["min_hex_coverage"]:
            ww = np.where(np.isfinite(hv), hexes.pop_w, 0.0)
            if ww.sum() > 0:
                shade = float(np.nansum(np.nan_to_num(hv) * ww) / ww.sum())
                batches.append(sa)
    raw, comps, diag = _composite(allidx, T, hex_km2, shade)
    rng = np.random.default_rng(ctx.seed)
    B = ctx.cfg["bootstrap"]["n_resamples"]
    ci = None
    warnings = []
    if hexes.n_hex >= ctx.cfg["bootstrap"]["min_units"]:
        sims = [_composite(rng.integers(0, hexes.n_hex, hexes.n_hex), T, hex_km2, shade)[0] for _ in range(B)]
        ci = [float(np.percentile(sims, 2.5)), float(np.percentile(sims, 97.5))]
    else:
        warnings.append("bootstrap_insufficient_units")
    missing = [k for k, v in comps.items() if v is None]
    tier = spec.tier_max_without_field
    if missing:
        warnings.append("partial_method_missing")
        warnings += [f"component_missing_{k}" for k in missing]
        tier -= 1
    return computed_obs(spec, hood, ctx, bounds, raw, ci, hexes.n_hex, "network_model", batches,
                        tier=tier, warnings=warnings,
                        components={"scores": {k: (None if v is None else round(v, 4)) for k, v in comps.items()},
                                    "weights": WEIGHTS, **diag})
