from __future__ import annotations

import numpy as np


def bootstrap_mean(values, weights=None, n_resamples: int = 1000, min_units: int = 5,
                   seed: int = 2027) -> dict:
    """میانگین (وزنی) با بازه ۹۵٪ بوت‌استرپ صدکی. وزن‌ها هم‌طول values هستند."""
    v = np.asarray(values, dtype=float)
    wts = None if weights is None else np.asarray(weights, dtype=float)
    mask = ~np.isnan(v)
    if wts is not None:
        mask &= ~np.isnan(wts) & (wts >= 0)
    v = v[mask]
    wts = None if wts is None else wts[mask]
    if wts is not None and wts.sum() <= 0:
        wts = None
    n = int(len(v))
    if n == 0:
        return {"mean": None, "ci": None, "warnings": ["no_units"], "n": 0}
    mean = float(np.average(v, weights=wts))
    if n < min_units:
        return {"mean": round(mean, 4), "ci": None,
                "warnings": ["bootstrap_insufficient_units"], "n": n}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_resamples, n))
    if wts is None:
        means = v[idx].mean(axis=1)
    else:
        ww = wts[idx]
        tot = ww.sum(axis=1)
        tot[tot == 0] = np.nan
        means = (v[idx] * ww).sum(axis=1) / tot
        means = means[~np.isnan(means)]
    return {"mean": round(mean, 4),
            "ci": [round(float(np.percentile(means, 2.5)), 4),
                   round(float(np.percentile(means, 97.5)), 4)],
            "warnings": [], "n": n}



def bootstrap_stat(values, stat, n_resamples: int = 1000, min_units: int = 5, seed: int = 2027) -> dict:
    """بوتاسترپ صدکی برای هر آماره (میانه، نسبت، ترکیب)."""
    v = np.asarray(values, dtype=float)
    n = len(v)
    if n == 0:
        return {"value": None, "ci": None, "n": 0, "warnings": ["no_units"]}
    est = float(stat(v))
    if n < min_units:
        return {"value": est, "ci": None, "n": n, "warnings": ["bootstrap_insufficient_units"]}
    rng = np.random.default_rng(seed)
    sims = np.asarray([stat(v[rng.integers(0, n, n)]) for _ in range(n_resamples)], dtype=float)
    sims = sims[np.isfinite(sims)]
    return {"value": est, "ci": [float(np.percentile(sims, 2.5)), float(np.percentile(sims, 97.5))],
            "n": n, "warnings": []}


def bootstrap_rows(rows: list, stat, n_resamples: int = 1000, min_units: int = 5, seed: int = 2027) -> dict:
    """بوتاسترپ خوشهای روی رکوردها (بلوک، شکایت، پروژه) با آماره دلخواه روی فهرست."""
    n = len(rows)
    if n == 0:
        return {"value": None, "ci": None, "n": 0, "warnings": ["no_units"]}
    est = stat(rows)
    if est is None:
        return {"value": None, "ci": None, "n": n, "warnings": ["statistic_undefined"]}
    if n < min_units:
        return {"value": float(est), "ci": None, "n": n, "warnings": ["bootstrap_insufficient_units"]}
    rng = np.random.default_rng(seed)
    sims = []
    for _ in range(n_resamples):
        s = stat([rows[i] for i in rng.integers(0, n, n)])
        if s is not None:
            sims.append(s)
    return {"value": float(est), "ci": [float(np.percentile(sims, 2.5)), float(np.percentile(sims, 97.5))],
            "n": n, "warnings": []}


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def poisson_ci(c: float, z: float = 1.96):
    return [max(0.0, c - z * c ** 0.5), c + z * max(c, 1.0) ** 0.5]
