"""گراف شواهد (بخش ۸ و گام چهارم): گرههای مکان/شاخص/منبع/ادعا/سنجه کمکی؛ یالهای پشتیبان، تناقض، منشأ.

تناقضها حذف نمیشوند؛ ذخیره و نمایش داده میشوند چون خودشان یافتهاند.
"""
from __future__ import annotations


def _std_of(ref: str, obs_map: dict, aux: dict):
    if ref.startswith("aux:"):
        a = aux.get(ref[4:])
        return None if not a else (a.get("std"), a.get("tier", 1))
    o = obs_map.get(ref)
    if o is None or o.status != "computed" or o.value_standardized is None:
        return None
    return (o.value_standardized, o.reliability_tier)


def detect_conflicts(observations: list, aux: dict, conv_cfg: dict) -> list:
    obs_map = {o.indicator_id: o for o in observations}
    pairs = list(conv_cfg.get("pairs", []))
    if conv_cfg.get("auto_admin_duplicates", True):
        for k in aux:
            if k.startswith("admin:"):
                pairs.append({"a": k[6:], "b": "aux:" + k, "note_fa": "مقدار اداری در برابر روش داده باز"})
    thr = conv_cfg.get("max_std_diff", 30)
    out = []
    for p in pairs:
        a, b = _std_of(p["a"], obs_map, aux), _std_of(p["b"], obs_map, aux)
        if a is None or b is None or a[0] is None or b[0] is None:
            continue
        d = abs(a[0] - b[0])
        rec = {"a": p["a"], "b": p["b"], "std_a": a[0], "std_b": b[0], "diff": round(d, 1),
               "note_fa": p.get("note_fa"), "type": "convergent" if d <= thr else "direction_disagreement",
               "severity": round(min(1.0, d / 100), 2), "resolution_status": "open" if d > thr else "n/a"}
        out.append(rec)
    return out


def build_evidence_graph(hood, observations: list, specs: dict, aux: dict, source_status: dict,
                         conflicts: list, batches: dict) -> dict:
    nodes, edges = [{"id": "loc", "type": "location", "label": hood.name_fa}], []
    for s, st in source_status.items():
        nodes.append({"id": "src:" + s, "type": "source", "label": s, "ok": st.get("ok")})
    for o in observations:
        if o.status != "computed":
            continue
        nid = "ind:" + o.indicator_id
        nodes.append({"id": nid, "type": "indicator", "label": specs[o.indicator_id].name_fa,
                      "std": o.value_standardized, "tier": o.reliability_tier, "flag": o.source_flag})
        edges.append({"from": nid, "to": "loc", "rel": "describes"})
        for src in (o.provenance.connector_versions if o.provenance else {}):
            edges.append({"from": nid, "to": "src:" + src, "rel": "derived_from"})
    for k, a in aux.items():
        nodes.append({"id": "aux:" + k, "type": "aux_measure", "label": a.get("name_fa", k), "std": a.get("std")})
        edges.append({"from": "aux:" + k, "to": "src:" + str(a.get("source", "")).split(":")[0], "rel": "derived_from"})
    for kind in ("projects", "events"):
        b = batches.get(kind)
        if b is None:
            continue
        for i, r in enumerate(b.payload["records"][:200]):
            cid = f"claim:{kind}:{i}"
            nodes.append({"id": cid, "type": "claim", "label": (r.get("project_title") or r.get("event_title") or "")[:60],
                          "evidence_span": r.get("evidence_span"), "url": r.get("_source_url")})
            edges.append({"from": cid, "to": "src:" + kind, "rel": "extracted_from"})
    for c in conflicts:
        a = "ind:" + c["a"] if not c["a"].startswith("aux:") else c["a"]
        b = c["b"] if c["b"].startswith("aux:") else "ind:" + c["b"]
        edges.append({"from": a, "to": b, "rel": "contradicts" if c["type"] != "convergent" else "supports",
                      "diff": c["diff"]})
    return {"nodes": nodes, "edges": edges,
            "summary": {"nodes": len(nodes), "edges": len(edges),
                        "conflicts_open": sum(1 for c in conflicts if c["type"] != "convergent"),
                        "convergent_pairs": sum(1 for c in conflicts if c["type"] == "convergent")}}
