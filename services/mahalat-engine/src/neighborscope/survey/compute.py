"""محاسبه شاخص‌های پیمایش میدانی و سنجه‌های کمکی.

قواعد: مقیاس گویه‌ها به ۰ تا ۱۰۰ نرمال می‌شود، گویه معکوس برمی‌گردد،
پاسخ‌گوی کمتر از `min_n` شاخص را «اندازه‌گیری‌نشده» می‌کند و گروه‌های
جنسیت/سن فقط با شمار کافی گزارش می‌شوند.
"""
from __future__ import annotations

import numpy as np

from ..core.context import computed_obs, null_obs
from ..core.uncertainty import bootstrap_mean

GENDER_VALUES = {
    "female": ("f", "female", "woman", "زن", "2"),
    "male": ("m", "male", "man", "مرد", "1"),
}


def _item_bounds(item: dict, survey_cfg: dict) -> tuple[float, float]:
    kind = item.get("type", "likert")
    if kind == "likert":
        scale = survey_cfg.get("likert") or {}
        return float(scale.get("min", 1)), float(scale.get("max", 5))
    if kind == "binary":
        return 0.0, 1.0
    if kind == "days7":
        return 0.0, 7.0
    return 0.0, 1.0


def _item_pct(value, item: dict, survey_cfg: dict) -> float | None:
    if value is None:
        return None
    lo, hi = _item_bounds(item, survey_cfg)
    v = float(value)
    if item.get("reverse"):
        v = hi + lo - v
    if hi <= lo:
        return None
    return 100.0 * (v - lo) / (hi - lo)


def _respondent_scores(respondents: list, item_keys: list, items: dict,
                       survey_cfg: dict) -> tuple[np.ndarray, np.ndarray]:
    scores, weights = [], []
    for rec in respondents:
        vals = [_item_pct(rec.get(k), items[k], survey_cfg) for k in item_keys if k in rec]
        vals = [v for v in vals if v is not None]
        if not vals:
            continue
        scores.append(float(np.mean(vals)))
        weights.append(float(rec.get("weight") or 1.0))
    return np.asarray(scores, dtype=float), np.asarray(weights, dtype=float)


def _gender_of(rec: dict) -> str | None:
    g = str(rec.get("gender") or "").strip().lower()
    if not g:
        return None
    for label, values in GENDER_VALUES.items():
        if g in values:
            return label
    return None


def _age_group(rec: dict, split_at: float) -> str | None:
    age = rec.get("age")
    if age is None:
        return None
    return f"under_{int(split_at)}" if float(age) < split_at else f"over_{int(split_at)}"


def _group_stats(respondents: list, item_keys: list, items: dict, survey_cfg: dict,
                 groups_cfg: dict, seed: int) -> dict:
    out: dict[str, dict] = {}
    gender_cfg = (groups_cfg.get("gender") or {})
    age_cfg = (groups_cfg.get("age") or {})
    split_at = float(age_cfg.get("split_at", 30))
    for group_name in ("gender", "age"):
        buckets: dict[str, list] = {}
        for rec in respondents:
            label = _gender_of(rec) if group_name == "gender" else _age_group(rec, split_at)
            if label:
                buckets.setdefault(label, []).append(rec)
        stats = {}
        for label, rows in buckets.items():
            vals, wts = _respondent_scores(rows, item_keys, items, survey_cfg)
            if len(vals) == 0:
                continue
            bs = bootstrap_mean(vals, weights=wts, n_resamples=400, min_units=10, seed=seed)
            stats[label] = {"std": bs["mean"], "std_ci": bs["ci"], "n": bs["n"]}
        if len(stats) == 2:
            out[group_name] = stats
    return out


def _filter_rows(respondents: list, spec_id: str, survey_cfg: dict) -> list:
    definition = (survey_cfg.get("indicators") or {}).get(spec_id) or {}
    flt = definition.get("filter") or {}
    if "age_lt" in flt:
        limit = float(flt["age_lt"])
        return [r for r in respondents if r.get("age") is not None and float(r["age"]) < limit]
    return respondents


def survey_indicator(spec, batch, survey_cfg: dict, hood, frame, ctx, bounds):
    items_cfg = survey_cfg.get("items") or {}
    definition = (survey_cfg.get("indicators") or {}).get(spec.id)
    if not definition:
        return null_obs(spec, hood, ctx, "not_implemented", "not_measured")
    item_keys = [k for k in definition.get("items", []) if k in items_cfg]
    respondents = _filter_rows(batch.payload.get("respondents") or [], spec.id, survey_cfg)
    min_n = int(survey_cfg.get("min_n", 30))
    if len(respondents) < min_n:
        return null_obs(spec, hood, ctx, "survey_n_below_min", "field",
                        warnings=[f"survey_n_{len(respondents)}_lt_{min_n}"])
    scores, weights = _respondent_scores(respondents, item_keys, items_cfg, survey_cfg)
    if len(scores) < min_n:
        return null_obs(spec, hood, ctx, "survey_n_below_min", "field",
                        warnings=[f"valid_answers_{len(scores)}_lt_{min_n}"])
    bs = bootstrap_mean(scores, weights=weights, n_resamples=ctx.cfg["bootstrap"]["n_resamples"],
                        min_units=ctx.cfg["bootstrap"]["min_units"], seed=ctx.seed)
    if bs["mean"] is None:
        return null_obs(spec, hood, ctx, "no_data", "field", warnings=bs["warnings"])
    groups = _group_stats(respondents, item_keys, items_cfg, survey_cfg,
                          survey_cfg.get("groups") or {}, ctx.seed)
    warnings = list(bs["warnings"])
    if len(respondents) < survey_cfg.get("min_n_group", 50):
        warnings.append("groups_below_min_n")
    return computed_obs(spec, hood, ctx, bounds, float(bs["mean"]), bs["ci"], bs["n"], "field",
                        [batch], tier=3, warnings=warnings,
                        components={"items": item_keys, "scale_0_100": True, "groups": groups})


def survey_aux(batch, survey_cfg: dict, frame, ctx) -> dict:
    items_cfg = survey_cfg.get("items") or {}
    respondents = batch.payload.get("respondents") or []
    out = {}
    for key, definition in (survey_cfg.get("aux") or {}).items():
        item_keys = [k for k in definition.get("items", []) if k in items_cfg]
        scores, weights = _respondent_scores(respondents, item_keys, items_cfg, survey_cfg)
        if len(scores) == 0:
            continue
        bs = bootstrap_mean(scores, weights=weights, n_resamples=400,
                            min_units=ctx.cfg["bootstrap"]["min_units"], seed=ctx.seed)
        groups = _group_stats(respondents, item_keys, items_cfg, survey_cfg,
                              survey_cfg.get("groups") or {}, ctx.seed)
        out[key] = {
            "name_fa": definition.get("name_fa", key),
            "value": bs["mean"],
            "std": None if bs["mean"] is None else round(float(bs["mean"]), 1),
            "std_ci": bs["ci"],
            "n": bs["n"],
            "tier": 3,
            "source": "survey",
            "warnings": list(bs["warnings"]) + (["groups_below_min_n"]
                                                if len(scores) < survey_cfg.get("min_n_group", 50) else []),
            "groups": groups,
        }
    return out


__all__ = ["survey_indicator", "survey_aux"]
