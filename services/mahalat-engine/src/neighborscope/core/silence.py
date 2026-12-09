"""قواعد حق سکوت در سطح تجمیع."""
from __future__ import annotations


def capital_score(obs: list, min_valid: int = 3, capital: str | None = None) -> dict:
    valid = [o for o in obs if o.status == "computed" and o.value_standardized is not None]
    unmeasured = [o.indicator_id for o in obs if o.status != "computed"]
    flags = []
    if capital == "S" and not any(o.source_flag == "field" for o in valid):
        flags.append("low_social_validity")
    if len(valid) < min_valid:
        return {"score": None, "status": "null_quality_block",
                "reason": f"only_{len(valid)}_valid_indicators", "n_valid": len(valid),
                "n_total": len(obs), "unmeasured": unmeasured, "warnings": flags}
    score = sum(o.value_standardized for o in valid) / len(valid)
    if len(valid) < len(obs):
        flags.append("partial_capital_coverage")
    return {"score": round(score, 1), "status": "computed", "n_valid": len(valid),
            "n_total": len(obs), "unmeasured": unmeasured, "warnings": flags,
            "min_tier": min(o.reliability_tier for o in valid)}
