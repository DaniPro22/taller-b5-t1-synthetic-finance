"""Typed row contracts for canonical point-in-time tables."""

from __future__ import annotations

import json
import math
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)


class NativeFrequency(StrEnum):
    """Supported source frequencies."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"


class VariableType(StrEnum):
    """Economic aggregation semantics."""

    STOCK = "stock"
    FLOW_SUM = "flow_sum"
    FLOW_AVERAGE = "flow_average"
    INDEX = "index"
    RATE = "rate"
    PRICE = "price"
    RATIO = "ratio"
    COUNT = "count"


class FundamentalVariableType(StrEnum):
    """Aggregation semantics allowed by the fundamental long contract."""

    STOCK = "stock"
    FLOW_SUM = "flow_sum"
    FLOW_AVERAGE = "flow_average"
    RATIO = "ratio"


class AvailabilityPrecision(StrEnum):
    """Precision with which a source release became usable."""

    TIMESTAMP = "timestamp"
    DATE_ONLY = "date_only"
    INFERRED = "inferred"


class SplitName(StrEnum):
    """Frozen chronological experiment partitions."""

    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"


class Sector(StrEnum):
    """Sector scope approved for the common experiment."""

    ENERGY = "Energy"
    UTILITIES = "Utilities"


class ContractModel(BaseModel):
    """Strict immutable base for canonical records."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
        str_strip_whitespace=True,
    )


def _as_utc(value: datetime | None, *, field_name: str) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")
    return value.astimezone(UTC)


def _validate_lineage_json(value: str) -> str:
    try:
        payload = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError("lineage_json must contain valid JSON") from exc
    if not isinstance(payload, dict):
        raise ValueError("lineage_json must encode a JSON object")
    return value


class MacroObservationPIT(ContractModel):
    """One official macro observation or revision with availability lineage."""

    series_id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    source_dataset: str = Field(min_length=1)
    geo: str = Field(min_length=1)
    sector_scope: str = Field(min_length=1)
    native_frequency: NativeFrequency
    variable_type: VariableType
    reference_start: date
    reference_end: date
    release_at_ts: datetime
    available_at_ts: datetime
    vintage_at_ts: datetime | None = None
    value: float
    unit: str = Field(min_length=1)
    seasonal_adjustment: str | None = None
    is_revision: bool
    revision_number: int | None = Field(default=None, ge=0)
    availability_precision: AvailabilityPrecision
    quality_flag: str = Field(min_length=1)
    source_url_or_id: str = Field(min_length=1)
    raw_hash: str = Field(min_length=1)
    run_id: str = Field(min_length=1)

    @field_validator("release_at_ts", "available_at_ts", "vintage_at_ts")
    @classmethod
    def timestamps_are_utc(
        cls,
        value: datetime | None,
        info: ValidationInfo,
    ) -> datetime | None:
        return _as_utc(value, field_name=info.field_name)

    @model_validator(mode="after")
    def temporal_order_is_valid(self) -> MacroObservationPIT:
        if self.reference_start > self.reference_end:
            raise ValueError("reference_start must be on or before reference_end")
        if self.available_at_ts < self.release_at_ts:
            raise ValueError("available_at_ts cannot precede release_at_ts")
        return self


class MacroDailyStatePIT(ContractModel):
    """Latest legally available macro state on one civil date."""

    date: date
    series_id: str = Field(min_length=1)
    last_known_value: float | None = None
    last_release_at_ts: datetime | None = None
    days_since_release: int | None = Field(default=None, ge=0)
    is_release_day: bool
    is_official_observation: bool
    official_value: float | None = None
    observed_mask: Literal[0, 1]
    native_frequency: NativeFrequency
    variable_type: VariableType
    transform_id: str = Field(min_length=1)
    split: SplitName

    @field_validator("last_release_at_ts")
    @classmethod
    def release_timestamp_is_utc(cls, value: datetime | None) -> datetime | None:
        return _as_utc(value, field_name="last_release_at_ts")

    @model_validator(mode="after")
    def official_flag_matches_value(self) -> MacroDailyStatePIT:
        if self.is_official_observation != (self.official_value is not None):
            raise ValueError("official_value must be present exactly on official observations")
        return self


class SyntheticDailySample(ContractModel):
    """One generated daily value with uncertainty and complete lineage."""

    run_id: str = Field(min_length=1)
    model_id: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    seed: int = Field(ge=0)
    sample_id: int = Field(ge=0)
    series_id: str = Field(min_length=1)
    date: date
    synthetic_value_raw: float
    synthetic_value_projected: float
    q05: float | None = None
    q50: float | None = None
    q95: float | None = None
    constraint_violation_raw: float = Field(ge=0)
    constraint_violation_final: float = Field(ge=0)
    conditioning_start: date
    conditioning_end: date
    max_available_at_used: datetime
    is_synthetic: Literal[True]
    lineage_json: str

    @field_validator("max_available_at_used")
    @classmethod
    def max_availability_is_utc(cls, value: datetime) -> datetime:
        normalized = _as_utc(value, field_name="max_available_at_used")
        assert normalized is not None
        return normalized

    @field_validator("lineage_json")
    @classmethod
    def lineage_is_json_object(cls, value: str) -> str:
        return _validate_lineage_json(value)

    @model_validator(mode="after")
    def generated_interval_is_valid(self) -> SyntheticDailySample:
        if self.conditioning_start > self.conditioning_end:
            raise ValueError("conditioning_start must be on or before conditioning_end")
        quantiles = (self.q05, self.q50, self.q95)
        if all(value is not None for value in quantiles):
            q05, q50, q95 = quantiles
            assert q05 is not None and q50 is not None and q95 is not None
            if not q05 <= q50 <= q95:
                raise ValueError("quantiles must satisfy q05 <= q50 <= q95")
        return self


class FundamentalObservationPIT(ContractModel):
    """One canonical long-form SEC fundamental observation."""

    ticker: str = Field(min_length=1)
    cik: str = Field(min_length=1)
    sector: Sector
    feature_id: str = Field(min_length=1)
    variable_type: FundamentalVariableType
    period_start: date | None = None
    period_end: date
    available_at_ts: datetime
    accession_number: str = Field(min_length=1)
    form: str = Field(min_length=1)
    value: float
    unit: str = Field(min_length=1)
    is_reliable: bool
    is_restatement: bool
    availability_precision: AvailabilityPrecision
    source_table: str = Field(min_length=1)
    lineage_json: str

    @field_validator("available_at_ts")
    @classmethod
    def availability_is_utc(cls, value: datetime) -> datetime:
        normalized = _as_utc(value, field_name="available_at_ts")
        assert normalized is not None
        return normalized

    @field_validator("lineage_json")
    @classmethod
    def lineage_is_json_object(cls, value: str) -> str:
        return _validate_lineage_json(value)

    @field_validator("value")
    @classmethod
    def value_is_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value

    @model_validator(mode="after")
    def accounting_period_is_valid(self) -> FundamentalObservationPIT:
        if self.period_start is not None and self.period_start > self.period_end:
            raise ValueError("period_start must be on or before period_end")
        return self
