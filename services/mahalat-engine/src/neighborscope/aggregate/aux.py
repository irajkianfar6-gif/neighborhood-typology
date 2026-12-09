"""سنجههای کمکی (غیر از ۴۰ شاخص) برای زنجیره و همگرایی: پیمایش، سهم پارک OSM، مقادیر اداری تکراری."""
from __future__ import annotations

from ..core.standardize import standardize
from ..spatial.geo import polygons_area, polygons_to_xy


def osm_green_share(frame, osm, leisure=("park", "garden")) -> dict | None:
    if osm is None:
        return None
    tot = 0.0
    for wy in osm.ways:
        if wy["tags"].get("leisure") not in leisure:
            continue
        a = osm.way_coords(wy)
        if len(a) < 4:
            continue
        if not bool(frame.inside([a[:, 0].mean()], [a[:, 1].mean()])[0]):
            continue
        tot += polygons_area(polygons_to_xy([[[tuple(p) for p in a]]], frame.proj))
    share = tot / frame.area_m2 if frame.area_m2 > 0 else None
    if share is None:
        return None
    return {"name_fa": "سهم مساحت پارک (OSM)", "value": round(share, 4),
            "std": standardize(share, 0.0, 0.25, "positive").value, "std_ci": None, "n": None, "tier": 1,
            "source": "overpass", "warnings": ["osm_polygon_completeness_unverified", "normative_bounds_0_025"]}


def compute_aux(frame, batches: dict, observations: list, specs: dict, cfg: dict, survey_cfg: dict, ctx) -> dict:
    aux = {}
    sv = batches.get("survey")
    if sv is not None and survey_cfg:
        from ..survey.compute import survey_aux
        aux.update(survey_aux(sv, survey_cfg, frame, ctx))
    og = osm_green_share(frame, batches["overpass"].payload if "overpass" in batches else None)
    if og is not None:
        aux["osm_green_share"] = og
    adm = batches.get("admin_values")
    if adm is not None:
        computed = {o.indicator_id: o for o in observations if o.status == "computed" and o.source_flag != "admin"}
        for iid, row in adm.payload["values"].items():
            if iid in computed and iid in specs and row["value"] is not None:
                b = (cfg["reference_distribution"]["bounds"].get(iid) or {})
                L = row["L"] if row["L"] is not None else b.get("L")
                U = row["U"] if row["U"] is not None else b.get("U")
                st = standardize(row["value"], L, U, specs[iid].direction).value
                aux["admin:" + iid] = {"name_fa": "مقدار اداری " + iid, "value": row["value"], "std": st, "std_ci": None,
                                       "n": row["n"], "tier": 2, "source": "admin:" + str(row["source"]), "warnings": []}
    return aux
