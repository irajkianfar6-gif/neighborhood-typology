"""زنجیره C→A→U→E→O در سطح دامنه خدمتی و شکاف نسبی هر گذار (بخش ۱۷ سند).

انتظار هر حلقه در فاز فعلی = مقدار حلقه قبل (انتظار خام) با پرچم naive_expectation؛ پس از تشکیل
گروه همتا (≥۱۰ محله) مدل شهری جایگزین میشود.
"""
from __future__ import annotations

import numpy as np

LINKS = ["C", "A", "U", "E", "O"]


def chain_member(ref: str, obs_map: dict, aux: dict):
    if ref.startswith("aux:"):
        a = aux.get(ref[4:])
        if not a or a.get("std") is None:
            return None
        return {"ref": ref, "std": a["std"], "ci": a.get("std_ci"), "tier": a.get("tier", 1)}
    o = obs_map.get(ref)
    if o is None or o.status != "computed" or o.value_standardized is None:
        return None
    ci = (o.components or {}).get("std_ci")
    return {"ref": ref, "std": o.value_standardized, "ci": ci if ci and ci[0] is not None else None,
            "tier": o.reliability_tier}


def build_chains(observations: list, aux: dict, chains_cfg: dict, seed: int = 2027) -> dict:
    obs_map = {o.indicator_id: o for o in observations}
    rng = np.random.default_rng(seed)
    D = chains_cfg.get("mc_draws", 2000)
    low = chains_cfg["low_threshold"]
    out = {}
    for dom, dc in chains_cfg["domains"].items():
        links, missing = {}, []
        for L in LINKS:
            mem = [m for m in (chain_member(r, obs_map, aux) for r in dc.get(L, [])) if m]
            if not mem:
                missing.append(L)
                links[L] = None
                continue
            lo = [m["ci"][0] if m["ci"] else m["std"] for m in mem]
            hi = [m["ci"][1] if m["ci"] else m["std"] for m in mem]
            links[L] = {"value": round(float(np.mean([m["std"] for m in mem])), 1),
                        "ci": [round(float(np.mean(lo)), 1), round(float(np.mean(hi)), 1)],
                        "tier": min(m["tier"] for m in mem), "members": [m["ref"] for m in mem]}
        gaps = []
        for a, b in zip(LINKS, LINKS[1:]):
            la, lb = links[a], links[b]
            if la is None or lb is None or la["value"] < 5:
                continue
            g = max(0.0, 1.0 - lb["value"] / la["value"])
            xa = rng.uniform(la["ci"][0], la["ci"][1] + 1e-9, D)
            xb = rng.uniform(lb["ci"][0], lb["ci"][1] + 1e-9, D)
            sims = np.maximum(0.0, 1.0 - xb / np.maximum(xa, 1.0))
            gaps.append({"transition": f"{a}->{b}", "gap": round(g, 3),
                         "ci": [round(float(np.percentile(sims, 2.5)), 3), round(float(np.percentile(sims, 97.5)), 3)],
                         "from_value": la["value"], "to_value": lb["value"],
                         "evidence_tier": min(la["tier"], lb["tier"])})
        pattern, main = None, None
        c, a_ = links["C"], links["A"]
        if c is not None and c["value"] < low and (a_ is None or a_["value"] < low):
            pattern = "C_low_A_low"
        if gaps:
            main = max(gaps, key=lambda g: g["gap"])
            if main["gap"] < 0.10:
                verdict = "no_clear_bottleneck"
            elif main["ci"][0] <= 0.05:
                verdict = "bottleneck_uncertain"
            else:
                verdict = "bottleneck"
            if pattern is None and verdict != "no_clear_bottleneck":
                fa, tb = main["transition"].split("->")
                pattern = f"{fa}_ok_{tb}_low"
        else:
            verdict = "insufficient_links" if pattern is None else "capacity_deficit"
        out[dom] = {"name_fa": dc.get("name_fa", dom), "links": links, "gaps": gaps,
                    "main_bottleneck": None if main is None else main["transition"],
                    "main_gap": None if main is None else main["gap"], "verdict": verdict, "pattern": pattern,
                    "unmeasured_links": missing, "warnings": ["naive_expectation_until_peer_model"]}
    return out


def kq_summary(observations: list, specs: dict, seed: int = 2027) -> dict:
    """K = میانگین شاخصهای ظرفیت/دسترسی؛ Q = میانگین استفاده/تجربه/پیامد. T نیازمند مدل همتا است."""
    rng = np.random.default_rng(seed)

    def agg(links):
        mem = [o for o in observations if o.status == "computed" and o.value_standardized is not None
               and specs[o.indicator_id].chain_link in links]
        if len(mem) < 3:
            return {"value": None, "n": len(mem), "reason": f"only_{len(mem)}_indicators"}
        sims = []
        for _ in range(1000):
            vals = []
            for o in mem:
                ci = (o.components or {}).get("std_ci") or [None, None]
                if ci[0] is None:
                    vals.append(o.value_standardized)
                else:
                    vals.append(rng.uniform(ci[0], ci[1] + 1e-9))
            sims.append(np.mean(vals))
        return {"value": round(float(np.mean([o.value_standardized for o in mem])), 1),
                "ci": [round(float(np.percentile(sims, 2.5)), 1), round(float(np.percentile(sims, 97.5)), 1)],
                "n": len(mem), "members": [o.indicator_id for o in mem],
                "min_tier": min(o.reliability_tier for o in mem)}

    return {"K": agg(("C", "A")), "Q": agg(("U", "E", "O")),
            "T": {"value": None, "reason": "peer_model_requires_10_neighborhoods"},
            "R": {"label": None, "reason": "requires_two_periods"}}
