"""محاسبات سطح شهر روی همه تحلیلهای یک دوره: گروه همتا، T، R، رتبه (فقط سطح ۳+)، و L/U صدکی."""
from __future__ import annotations

import numpy as np


def _std_map(card: dict) -> dict:
    return {r["indicator_id"]: r.get("value_standardized") for r in card["indicators"]
            if r.get("status") == "computed"}


def peers_and_T(cards: list, cfg: dict, seed: int = 2027) -> dict:
    """cards: [card] یک دوره، یک کارت برای هر محله. → {analysis_id: {peers, T, peer_table, rank}}"""
    pc = cfg["peers"]
    n = len(cards)
    if n < pc["min_hoods"]:
        return {"_status": f"insufficient_hoods_{n}_lt_{pc['min_hoods']}"}
    feats = pc["features"]
    X = np.asarray([[(_std_map(c).get(f) if _std_map(c).get(f) is not None else np.nan) for f in feats] for c in cards])
    col_mean = np.nanmean(np.where(np.isfinite(X), X, np.nan), axis=0)
    col_mean = np.where(np.isfinite(col_mean), col_mean, 50.0)
    X = np.where(np.isfinite(X), X, col_mean)
    sd = X.std(axis=0)
    sd[sd == 0] = 1.0
    Z = (X - X.mean(axis=0)) / sd
    K = np.asarray([np.nan if c["kqt"]["K"]["value"] is None else c["kqt"]["K"]["value"] for c in cards])
    Q = np.asarray([np.nan if c["kqt"]["Q"]["value"] is None else c["kqt"]["Q"]["value"] for c in cards])
    ok = np.isfinite(K) & np.isfinite(Q)
    res = {"_status": "ok", "_n": n}
    coef = None
    if ok.sum() >= pc["min_hoods"]:
        A = np.column_stack([np.ones(ok.sum()), K[ok]])
        coef, *_ = np.linalg.lstsq(A, Q[ok], rcond=None)
    rng = np.random.default_rng(seed)
    boots = []
    if coef is not None:
        idx_ok = np.where(ok)[0]
        for _ in range(500):
            s = rng.choice(idx_ok, len(idx_ok))
            Ab = np.column_stack([np.ones(len(s)), K[s]])
            boots.append(np.linalg.lstsq(Ab, Q[s], rcond=None)[0])
    order = np.argsort(-np.where(np.isfinite(Q), Q, -np.inf))
    rank = {int(i): r + 1 for r, i in enumerate(order) if np.isfinite(Q[i])}
    k = min(pc["k"], n - 1)
    all_ids = sorted({r["indicator_id"] for c in cards for r in c["indicators"]})
    city_mean = {}
    for iid in all_ids:
        vals = [_std_map(c).get(iid) for c in cards]
        vals = [v for v in vals if v is not None]
        city_mean[iid] = None if not vals else round(float(np.mean(vals)), 1)
    for i, c in enumerate(cards):
        d = np.sqrt(((Z - Z[i]) ** 2).sum(axis=1))
        d[i] = np.inf
        nb = list(np.argsort(d)[:k])
        table = []
        mine = _std_map(c)
        for iid in all_ids:
            pv = [_std_map(cards[j]).get(iid) for j in nb]
            pv = [v for v in pv if v is not None]
            pm = None if not pv else round(float(np.mean(pv)), 1)
            v = mine.get(iid)
            interp = None
            if v is not None and pm is not None:
                interp = "ضعیفتر از همتا" if v < pm - 10 else ("بهتر از همتا" if v > pm + 10 else "همسطح همتا")
            table.append({"indicator_id": iid, "value": v, "city_mean": city_mean[iid], "peer_mean": pm, "interp_fa": interp})
        T = None
        if coef is not None and ok[i]:
            exp = coef[0] + coef[1] * K[i]
            tb = [Q[i] / (b[0] + b[1] * K[i]) for b in boots if (b[0] + b[1] * K[i]) > 1]
            T = {"value": None if exp <= 1 else round(float(Q[i] / exp), 3), "expected_Q": round(float(exp), 1),
                 "ci": None if not tb else [round(float(np.percentile(tb, 2.5)), 3), round(float(np.percentile(tb, 97.5)), 3)],
                 "model": "OLS Q~K across city hoods", "n_hoods": int(ok.sum())}
        res[c["analysis_id"]] = {"peers": [cards[j]["hood"]["name_fa"] for j in nb], "peer_table": table, "T": T,
                                 "rank_Q": rank.get(i), "n_ranked": len(rank)}
    return res


def reproduction(card: dict, prev: dict | None) -> dict:
    if prev is None:
        return {"label": None, "reason": "requires_two_periods"}
    q, qp = card["kqt"]["Q"]["value"], prev["kqt"]["Q"]["value"]
    k, kp = card["kqt"]["K"]["value"], prev["kqt"]["K"]["value"]
    if q is None or qp is None:
        return {"label": None, "reason": "Q_missing_in_one_period"}
    dq = round(q - qp, 1)
    dk = None if k is None or kp is None else round(k - kp, 1)
    label = "improving" if dq > 3 else ("declining" if dq < -3 else "stable")
    flags = ["R_partial_two_periods"]
    if card.get("pipeline_version") != prev.get("pipeline_version"):
        flags.append("method_version_changed_compare_with_caution")
    return {"label": label, "dQ": dq, "dK": dk, "previous_period": prev["period"], "flag": flags,
            "components_used": ["dQ", "dK"]}


def percentile_bounds(cards: list, min_hoods: int) -> dict:
    vals = {}
    for c in cards:
        for r in c["indicators"]:
            if r.get("status") == "computed" and r.get("value_raw") is not None:
                vals.setdefault(r["indicator_id"], []).append(r["value_raw"])
    return {k: {"L": float(np.percentile(v, 5)), "U": float(np.percentile(v, 95)), "n": len(v)}
            for k, v in sorted(vals.items()) if len(v) >= min_hoods}
