"""گیت انتشار: قواعد سرکوب داده و سطوح دسترسی (سیاست publication_policy_v0_4).

سطح ۱ عمومی: پروفایل راهحلمحور، بدون رتبه، بدون گروه کوچک، فقط شاخصهای کمحساس.
سطح ۲ مشارکتی: + زنجیره دامنهای، گلوگاه، فرضیه.   سطح ۳ مدیریتی: + T، R، تفکیک گروهی، تناقض، کارت تصمیم.
سطح ۴ تحلیلی: همه چیز.
"""
from __future__ import annotations

import copy

L2_PLUS = ("domain_chains", "diagnoses")
L3_PLUS = ("decision_cards", "conflicts", "equity", "peers", "rankings", "calibration", "evidence_graph_summary")


def publication_gate(rec: dict, policy: dict, level: int = 1) -> dict:
    blocks = []
    if rec.get("subject") in policy["never_public"] and level <= 2:
        blocks.append("subject_in_never_public")
    min_n = policy["min_direct_n_group_public"] if level == 1 else policy["min_direct_n_group_managerial"]
    if rec.get("n_group") is not None and rec["n_group"] < min_n:
        blocks.append("group_below_min_n")
    if rec.get("hex_population") is not None and rec["hex_population"] < policy["min_hex_population_display"]:
        blocks.append("hex_population_below_min")
    if rec.get("ci_width") is not None and rec["ci_width"] > policy["suppress_if_ci_width_gt"]:
        blocks.append("ci_too_wide")
    if policy.get("require_uncertainty_display") and not rec.get("uncertainty_shown", False):
        blocks.append("uncertainty_missing")
    if policy.get("require_allowed_use_block") and rec.get("allowed_use") is None:
        blocks.append("allowed_use_missing")
    return {"publishable": not blocks, "blocks": blocks}


def _suppress_groups(groups: dict, min_n: int) -> dict:
    out = {}
    for g, labs in (groups or {}).items():
        out[g] = {k: (v if (v.get("n") or 0) >= min_n else {"suppressed": "group_below_min_n"}) for k, v in labs.items()}
    return out


def filter_card_for_level(card: dict, policy: dict, level: int) -> dict:
    c = copy.deepcopy(card)
    c["access_level"] = level
    if level >= 4:
        return c
    min_n = policy["min_direct_n_group_public"] if level == 1 else policy["min_direct_n_group_managerial"]
    if level < 3:
        for k in L3_PLUS:
            c.pop(k, None)
        if "kqt" in c:
            c["kqt"] = {k: v for k, v in c["kqt"].items() if k in ("K", "Q")}
    if level < 2:
        for k in L2_PLUS:
            c.pop(k, None)
        c.pop("boundary_sensitivity", None)
    for a in (c.get("aux_measures") or {}).values():
        a["groups"] = _suppress_groups(a.get("groups"), min_n) if level >= 3 else None
    if level < 3:
        for d in c.get("diagnoses") or []:
            d.pop("equity", None)
    kept, blocked = [], []
    for row in c["indicators"]:
        comp = row.get("components") or {}
        if "groups" in comp:
            comp["groups"] = _suppress_groups(comp["groups"], min_n) if level >= 3 else None
        if row["status"] != "computed" or level >= 3:
            kept.append(row)
            continue
        lo, hi = (row.get("std_ci") or [None, None])
        rec = {"subject": row["indicator_id"], "ci_width": None if lo is None else hi - lo,
               "uncertainty_shown": True, "allowed_use": c.get("allowed_use")}
        g = publication_gate(rec, policy, level)
        if row.get("public_sensitive") and level == 1:
            g["blocks"].append("sensitive_indicator")
        if g["blocks"]:
            blocked.append({"indicator_id": row["indicator_id"], "blocks": g["blocks"]})
            row = {k: row[k] for k in ("indicator_id", "name_fa", "capital", "chain_link")}
            row.update({"status": "suppressed", "suppression": g["blocks"]})
        kept.append(row)
    c["indicators"] = kept
    c["suppressed"] = blocked
    if level == 1:
        c["framing"] = policy.get("public_framing", "solution_oriented")
    return c
