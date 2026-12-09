"""محاسبه مشترک شاخص‌های «سهم جمعیت در آستانه زمانی پیاده»."""
from __future__ import annotations

import numpy as np

from ..core.uncertainty import bootstrap_mean


def access_share(frame, points: list, threshold_min: float, cfg: dict, seed: int) -> dict:
    minutes = frame.walk_minutes_to(points, cutoff_min=max(threshold_min * 2, 30))
    within = (minutes <= threshold_min).astype(float)
    w = np.asarray(frame.pop_w, dtype=float)
    warnings = []
    if frame.unconnected_share() > 0.10:
        warnings.append("hexes_unconnected_counted_as_no_access")
    if w.sum() <= 0:
        return {"raw": None, "reason": "population_weights_zero", "warnings": warnings}
    bs = bootstrap_mean(within, weights=w, n_resamples=cfg["bootstrap"]["n_resamples"],
                        min_units=cfg["bootstrap"]["min_units"], seed=seed)
    finite = minutes[np.isfinite(minutes)]
    comp = {"n_facilities_in_reach_area": len(points),
            "median_minutes": None if len(finite) == 0 else round(float(np.median(finite)), 1),
            "hex_within": [int(v) for v in within],
            "hex_values": [None if not np.isfinite(m) else round(float(m), 2) for m in minutes],
            "hex_score": [100.0 * float(v) for v in within]}
    return {"raw": float(np.average(within, weights=w)), "ci": bs["ci"], "n": bs["n"],
            "warnings": warnings + bs["warnings"], "components": comp}
