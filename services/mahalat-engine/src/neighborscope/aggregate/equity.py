"""موتور عدالت (بخش ۱۹ سند). حکم «نابرابر» فقط اگر: اختلاف ≥ ۱۵، n هر گروه ≥ ۵۰، بازهها همپوشان نباشند.

دو منبع: (۱) گروههای پیمایش (جنسیت، سن) برای شاخصهای میدانی؛ (۲) پراکندگی فضایی هگزها که فقط
«سیگنال» است، نه حکم (هگز واحد گروه اجتماعی نیست).
"""
from __future__ import annotations

import numpy as np

MIN_EG = 15.0


def group_verdict(a: dict, b: dict, min_n: int) -> dict:
    if a["std"] is None or b["std"] is None:
        return {"verdict": "insufficient_data"}
    eg = abs(a["std"] - b["std"])
    if a["n"] < min_n or b["n"] < min_n:
        v = "insufficient_n"
    elif eg < MIN_EG:
        v = "no_significant_inequality"
    elif a["std_ci"] and b["std_ci"] and not (a["std_ci"][1] < b["std_ci"][0] or b["std_ci"][1] < a["std_ci"][0]):
        v = "overlapping_ci"
    else:
        v = "unequal"
    return {"eg": round(eg, 1), "verdict": v, "disadvantaged": None if v != "unequal" else
            ("a" if a["std"] < b["std"] else "b")}


def spatial_signal(scores: list, pop_w) -> dict | None:
    s = np.asarray([np.nan if v is None else v for v in scores], dtype=float)
    w = np.asarray(pop_w, dtype=float)
    m = np.isfinite(s) & (w > 0)
    if m.sum() < 5:
        return None
    s, w = s[m], w[m]
    o = np.argsort(s)
    cw = np.cumsum(w[o]) / w.sum()
    bot = o[cw <= 0.2] if (cw <= 0.2).any() else o[:1]
    top = o[cw >= 0.8] if (cw >= 0.8).any() else o[-1:]
    eg = float(np.average(s[top], weights=w[top]) - np.average(s[bot], weights=w[bot]))
    return {"eg_top20_bottom20": round(eg, 1), "pop_share_below_40": round(float(w[s < 40].sum() / w.sum()), 3),
            "hexes": int(m.sum()), "verdict": "spatial_signal" if eg >= MIN_EG else "low_dispersion",
            "note_fa": "هگز گروه اجتماعی نیست؛ فقط برای نشانیدهی ممیزی میدانی"}


def equity_report(observations: list, aux: dict, frame, survey_cfg: dict | None) -> dict:
    min_n = (survey_cfg or {}).get("min_n_group", 50)
    out, unequal = {}, []
    for o in observations:
        if o.status != "computed":
            continue
        comp = o.components or {}
        r = {}
        for g, labs in (comp.get("groups") or {}).items():
            ks = list(labs)
            if len(ks) == 2:
                gv = group_verdict(labs[ks[0]], labs[ks[1]], min_n)
                gv.update({"groups": {k: labs[k] for k in ks}})
                if gv.get("disadvantaged"):
                    gv["disadvantaged"] = ks[0] if gv["disadvantaged"] == "a" else ks[1]
                    unequal.append({"ref": o.indicator_id, "group": g, "disadvantaged": gv["disadvantaged"], "eg": gv["eg"]})
                r[g] = gv
        if comp.get("hex_score") and frame is not None:
            sp = spatial_signal(comp["hex_score"], frame.pop_w)
            if sp:
                r["spatial"] = sp
        if r:
            out[o.indicator_id] = r
    for k, a in aux.items():
        for g, labs in (a.get("groups") or {}).items():
            ks = list(labs)
            if len(ks) == 2:
                gv = group_verdict(labs[ks[0]], labs[ks[1]], min_n)
                if gv.get("disadvantaged"):
                    gv["disadvantaged"] = ks[0] if gv["disadvantaged"] == "a" else ks[1]
                    unequal.append({"ref": "aux:" + k, "group": g, "disadvantaged": gv["disadvantaged"], "eg": gv["eg"]})
                out.setdefault("aux:" + k, {})[g] = dict(gv, groups=labs)
    return {"by_ref": out, "unequal": unequal,
            "rule_fa": "حکم نابرابر: اختلاف ≥ ۱۵، n هر گروه ≥ ۵۰، بازههای اطمینان ناهمپوشان، روش یکسان"}
