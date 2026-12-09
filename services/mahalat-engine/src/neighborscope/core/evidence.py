from __future__ import annotations

import math
from datetime import datetime


def freshness(retrieved_at: datetime, half_life_months: float, now: datetime) -> float:
    age_m = max(0.0, (now - retrieved_at).days / 30.44)
    return 0.5 ** (age_m / half_life_months)


def evidence_score(n_independent_streams: int, direction_agreement: float, fresh: float,
                   n_units: int | None, weights: dict) -> float:
    s_src = min(1.0, max(0.0, (n_independent_streams - 1) / 2))   # ۱ جریان=۰، ۳ جریان=۱
    s_agr = max(0.0, min(1.0, direction_agreement))
    s_n = 0.0 if n_units is None else min(1.0, math.log1p(n_units) / math.log1p(200))
    score = (weights["sources"] * s_src + weights["agreement"] * s_agr
             + weights["freshness"] * fresh + weights["n"] * s_n)
    return round(max(0.0, min(1.0, score)), 3)


def tier_cap(spec_tier_max_without_field: int, has_field_calibration: bool,
             calibration_passed: bool | None) -> int:
    if has_field_calibration and calibration_passed:
        return 3
    if has_field_calibration and calibration_passed is False:
        return 0            # proxy_invalidated
    return spec_tier_max_without_field
