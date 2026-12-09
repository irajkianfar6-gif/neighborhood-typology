"""مدل‌های داده هسته. قاعده حق سکوت در validator اعمال می‌شود: رکورد ناسازگار ساخته نمی‌شود."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, model_validator

Status = Literal["computed", "null_no_data", "null_quality_block"]
SourceFlag = Literal["remote_sensing", "network_model", "proxy", "field", "modeled", "admin", "not_measured"]
Scenario = Literal["restricted", "base", "extended"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Source(BaseModel):
    stream: str
    connector: str
    sla_days: int
    model_config = {"extra": "allow"}


class IndicatorSpec(BaseModel):
    id: str
    capital: str
    role: str
    chain_link: str | None
    name_fa: str
    direction: Literal["positive", "negative"]
    unit: str
    standardization: Literal["city_percentile", "absolute", "none"] = "city_percentile"
    status: Literal["implemented", "proxy", "planned", "unmeasured"]
    method_version: str
    tier_max_without_field: int
    sources: list[Source]
    allowed_null_reasons: list[str]
    model_config = {"extra": "allow"}


class Provenance(BaseModel):
    input_hash: str
    method_version: str
    retrieved_at: datetime
    connector_versions: dict[str, str]
    analyst: str
    run_seed: int
    boundary_scenario: Scenario = "base"
    reference_bounds: dict | None = None


class Observation(BaseModel):
    observation_id: UUID = Field(default_factory=uuid4)
    indicator_id: str
    location_id: UUID
    period_id: str
    group_code: str = "all"
    value_raw: float | None = None
    raw_unit: str | None = None
    value_standardized: float | None = None
    ci_low: float | None = None          # بازه روی مقدار خام
    ci_high: float | None = None
    n: int | None = None
    reliability_tier: int = Field(ge=0, le=5)
    evidence_score: float = Field(ge=0, le=1)
    source_flag: SourceFlag
    status: Status
    null_reason: str | None = None
    warnings: list[str] = []
    components: dict | None = None
    provenance: Provenance | None = None
    computed_at: datetime = Field(default_factory=utcnow)

    @model_validator(mode="after")
    def enforce_silence(self):
        if self.status == "computed":
            if self.value_raw is None:
                raise ValueError("status=computed با value_raw تهی مجاز نیست")
            if self.provenance is None:
                raise ValueError("رکورد computed بدون provenance مجاز نیست")
            if self.source_flag == "not_measured":
                raise ValueError("رکورد computed نمی‌تواند پرچم not_measured داشته باشد")
        else:
            if self.value_standardized is not None or self.value_raw is not None:
                raise ValueError("رکورد تهی نباید مقدار داشته باشد (حق سکوت)")
            if not self.null_reason:
                raise ValueError("رکورد تهی باید null_reason صریح داشته باشد")
        if self.value_standardized is not None and not 0 <= self.value_standardized <= 100:
            raise ValueError("value_standardized خارج از ۰ تا ۱۰۰")
        if self.source_flag in ("field", "modeled") and self.status == "computed":
            if self.ci_low is None or self.ci_high is None:
                raise ValueError("داده میدانی/مدل‌شده بدون بازه اطمینان مجاز نیست")
        if self.ci_low is not None and self.ci_high is not None and self.ci_low > self.ci_high:
            raise ValueError("ci_low بزرگ‌تر از ci_high است")
        return self
