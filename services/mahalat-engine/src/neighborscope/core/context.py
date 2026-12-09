"""زمینه اجرا و بسته داده‌ای که به هر شاخص داده می‌شود."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from .evidence import evidence_score, freshness
from .models import Observation, Provenance
from .standardize import standardize, standardize_interval


@dataclass
class Bounds:
    L: float | None
    U: float | None
    source: str | None = None


@dataclass
class SourceBatch:
    source_id: str
    payload: Any
    input_hash: str
    retrieved_at: datetime
    source_version: str = "0"
    quality_flags: list[str] = field(default_factory=list)


@dataclass
class Hood:
    location_id: UUID
    name_fa: str
    boundary_geojson: dict
    boundary_source: str = "user"
    boundary_confidence: float | None = None
    aliases: list = field(default_factory=list)


@dataclass
class RunContext:
    period: str
    cfg: dict
    seed: int = 2027
    analyst: str = "system"
    boundary_scenario: str = "base"
    now: datetime | None = None
    data: dict[str, SourceBatch] = field(default_factory=dict)   # source_id -> batch
    spatial: Any = None                                          # SpatialFrame

    def evidence(self, streams: int, agreement: float, retrieved: datetime, stream: str,
                 n: int | None) -> float:
        hl = self.cfg["evidence_score"]["freshness_half_life_months"].get(stream, 6)
        fr = freshness(retrieved, hl, self.now)
        return evidence_score(streams, agreement, fr, n, self.cfg["evidence_score"]["weights"])


def null_obs(spec, hood: Hood, ctx: RunContext, reason: str, source_flag: str,
             status: str = "null_no_data", warnings: list[str] | None = None) -> Observation:
    return Observation(indicator_id=spec.id, location_id=hood.location_id, period_id=ctx.period,
                       raw_unit=spec.unit, reliability_tier=0, evidence_score=0.0,
                       source_flag=source_flag, status=status, null_reason=reason,
                       warnings=list(warnings or []))


def hex_scores(values, bounds: Bounds, direction: str) -> list:
    """مقادیر خام هر هگز → امتیاز ۰ تا ۱۰۰ با همان مرز مرجع (برای عدالت فضایی و نقشه)."""
    out = []
    for v in values:
        if v is None or (isinstance(v, float) and v != v):
            out.append(None)
            continue
        out.append(standardize(float(v), bounds.L, bounds.U, direction).value)
    return out


def computed_obs(spec, hood: Hood, ctx: RunContext, bounds: Bounds, raw: float,
                 ci: list | None, n: int | None, source_flag: str, batches: list[SourceBatch],
                 tier: int, agreement: float = 1.0, warnings: list[str] | None = None,
                 components: dict | None = None, tier_ceiling: int | None = None) -> Observation:
    """رکورد محاسبهشده با استانداردسازی، بازه، اتکا و تبار داده.

    اگر مرز مرجع وجود ندارد (استانداردسازی صدکی شهری هنوز قفل نشده) مقدار خام با پرچم
    not_standardized ثبت میشود اما در امتیاز سرمایه و رتبهبندی وارد نمیشود.
    """
    import hashlib
    warnings = list(warnings or [])
    std = standardize(raw, bounds.L, bounds.U, spec.direction)
    std_value = std.value
    if std.status != "computed":
        if std.warnings == ["reference_bounds_missing"]:
            warnings.append("not_standardized_reference_bounds_missing")
            std_value = None
        else:
            return null_obs(spec, hood, ctx, reason=std.warnings[0] if std.warnings else "no_data",
                            source_flag=source_flag, status=std.status, warnings=warnings + std.warnings)
    lo, hi = (ci or [None, None])
    s_lo, s_hi = (None, None)
    if std_value is not None:
        s_lo, s_hi = standardize_interval(lo, hi, bounds.L, bounds.U, spec.direction)
    if ci is None:
        warnings.append("no_confidence_interval")
    for b in batches:
        warnings.extend(b.quality_flags)
    stream = spec.sources[0].stream if spec.sources else batches[0].source_id
    if source_flag == "field":
        stream = "field"
    elif source_flag == "admin":
        stream = "admin"
    ev = ctx.evidence(streams=len({b.source_id for b in batches}), agreement=agreement,
                      retrieved=min(b.retrieved_at for b in batches), stream=stream, n=n)
    h = hashlib.sha256("|".join(sorted(b.input_hash for b in batches)).encode()).hexdigest()
    prov = Provenance(input_hash=h, method_version=spec.method_version,
                      retrieved_at=min(b.retrieved_at for b in batches),
                      connector_versions={b.source_id: b.source_version for b in batches},
                      analyst=ctx.analyst, run_seed=ctx.seed,
                      boundary_scenario=ctx.boundary_scenario,
                      reference_bounds={"L": bounds.L, "U": bounds.U, "source": bounds.source})
    cap = spec.tier_max_without_field if tier_ceiling is None else tier_ceiling
    return Observation(indicator_id=spec.id, location_id=hood.location_id, period_id=ctx.period,
                       value_raw=round(float(raw), 4), raw_unit=spec.unit,
                       value_standardized=std_value,
                       ci_low=None if lo is None else round(float(lo), 4),
                       ci_high=None if hi is None else round(float(hi), 4),
                       n=n, reliability_tier=max(0, min(tier, cap)),
                       evidence_score=ev, source_flag=source_flag, status="computed",
                       warnings=sorted(set(warnings + std.warnings)),
                       components=dict(components or {}, std_ci=[s_lo, s_hi]),
                       provenance=prov)
