"""کالیبراسیون پروکسی با نقاط میدانی (گام چهارم): همبستگی رتبهای اسپیرمن و CV-RMSE.

قبولی (ρ ≥ ۰٫۵ و n ≥ ۲۰) → سقف اتکا ۳؛ رد → proxy_invalidated و اتکا ۰. میدان مرجع است، نه منبع دیگر.
"""
from __future__ import annotations

import numpy as np

from ..core.evidence import tier_cap


def _rank(a):
    o = np.argsort(a, kind="mergesort")
    r = np.empty(len(a))
    r[o] = np.arange(len(a))
    vals = np.asarray(a)
    for v in np.unique(vals):
        m = vals == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(x, y) -> float | None:
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return None
    rx, ry = _rank(x), _rank(y)
    return float(np.corrcoef(rx, ry)[0, 1])


def cv_rmse(x, y, k: int = 5, seed: int = 2027) -> float | None:
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    if n < k * 2:
        return None
    idx = np.random.default_rng(seed).permutation(n)
    err = []
    for f in range(k):
        te = idx[f::k]
        tr = np.setdiff1d(idx, te)
        A = np.column_stack([np.ones(len(tr)), x[tr]])
        coef, *_ = np.linalg.lstsq(A, y[tr], rcond=None)
        err.extend((coef[0] + coef[1] * x[te] - y[te]) ** 2)
    return float(np.sqrt(np.mean(err)))


def calibrate_observations(observations: list, frame, field_batch, specs: dict, cfg: dict, seed: int = 2027):
    """→ (observations_updated, report)"""
    cc = cfg["calibration"]
    pts = field_batch.payload["points"]
    report = {}
    out = []
    for o in observations:
        comp = o.components or {}
        hv = comp.get("hex_values") or comp.get("hex_score")
        mine = [p for p in pts if p["indicator_id"] == o.indicator_id and p["value"] is not None]
        if o.status != "computed" or not hv or not mine or o.source_flag == "field":
            out.append(o)
            continue
        k = frame.hex_index([p["lon"] for p in mine], [p["lat"] for p in mine])
        pairs = [(hv[kk], p["value"]) for p, kk in zip(mine, k) if kk >= 0 and hv[kk] is not None]
        n = len(pairs)
        rho = spearman([a for a, _ in pairs], [b for _, b in pairs]) if n >= 3 else None
        rmse = cv_rmse([a for a, _ in pairs], [b for _, b in pairs], seed=seed) if n >= 10 else None
        if n < cc["min_points"] or rho is None:
            report[o.indicator_id] = {"n": n, "spearman": rho, "status": "insufficient_points"}
            out.append(o)
            continue
        # جهت: برای شاخصهای منفی هم مقدار خام پروکسی و میدان همجهتاند (هر دو «بینظمی» را میسنجند)
        passed = rho >= cc["min_spearman"]
        cap = tier_cap(specs[o.indicator_id].tier_max_without_field, True, passed)
        upd = {"reliability_tier": cap if passed else 0,
               "warnings": sorted(set(o.warnings + ["field_calibrated" if passed else "proxy_invalidated"]))}
        report[o.indicator_id] = {"n": n, "spearman": round(rho, 3), "cv_rmse": None if rmse is None else round(rmse, 3),
                                  "status": "passed" if passed else "proxy_invalidated", "tier_after": upd["reliability_tier"]}
        out.append(o.model_copy(update=upd))
    return out, report
