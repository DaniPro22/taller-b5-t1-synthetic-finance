"""Validated and frozen feature registry for the low-frequency Macro MVP."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from synthfinance.data.schemas import NativeFrequency, VariableType
from synthfinance.settings import PROJECT_ROOT

DEFAULT_MACRO_REGISTRY_PATH = PROJECT_ROOT / "configs" / "data" / "macro_mvp.yaml"


class RegistryError(ValueError):
    """Raised when a feature registry is missing or violates the frozen contract."""


class SourceKind(StrEnum):
    """Approved source families; blocked entries may reserve a future adapter."""

    FRED_ALFRED = "fred_alfred"
    EIA = "eia"
    BAKER_HUGHES = "baker_hughes"
    BEA = "bea"


class Bounds(BaseModel):
    """Optional physical or economic bounds in original units."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    lower: float | None = None
    upper: float | None = None

    @model_validator(mode="after")
    def lower_does_not_exceed_upper(self) -> Bounds:
        if self.lower is not None and self.upper is not None and self.lower > self.upper:
            raise ValueError("bounds.lower cannot exceed bounds.upper")
        return self


class MacroFeatureSpec(BaseModel):
    """One immutable registry entry consumed by adapters and later model stages."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )

    series_id: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_]*$")
    display_name: str = Field(min_length=1)
    source: SourceKind
    source_code: str | None
    source_endpoint: str | None = None
    source_data_field: str = Field(default="value", min_length=1)
    source_facets: dict[str, str] = Field(default_factory=dict)
    native_frequency: NativeFrequency
    variable_type: VariableType
    sector_scope: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    seasonal_adjustment: str = Field(min_length=1)
    transform: str = Field(min_length=1)
    inverse_transform: str = Field(min_length=1)
    aggregation_constraint: str = Field(min_length=1)
    bounds: Bounds
    release_lag_policy: str = Field(min_length=1)
    release_lag_days: int = Field(ge=0)
    availability_precision: Literal["inferred"]
    vintage_policy: Literal["release_aware_latest_vintage"]
    tier: Literal["mvp"]
    enabled: bool
    blocked_reason: str | None
    source_url: str = Field(min_length=1)

    @field_validator("source_url")
    @classmethod
    def source_url_is_public_https(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("source_url must be a public HTTPS URL")
        return value

    @model_validator(mode="after")
    def status_fields_are_consistent(self) -> MacroFeatureSpec:
        if self.enabled:
            if not self.source_code:
                raise ValueError("enabled entries require source_code")
            if self.blocked_reason is not None:
                raise ValueError("enabled entries cannot have blocked_reason")
            if self.release_lag_policy == "unresolved":
                raise ValueError("enabled entries require a resolved release_lag_policy")
        elif not self.blocked_reason:
            raise ValueError("disabled entries require blocked_reason")
        if self.source is SourceKind.EIA:
            if not self.source_endpoint:
                raise ValueError("EIA entries require source_endpoint")
            if not self.source_facets:
                raise ValueError("EIA entries require source_facets")
        elif self.source_endpoint is not None or self.source_facets:
            raise ValueError("only EIA entries may define source_endpoint/source_facets")
        return self


class MacroRegistry(BaseModel):
    """Frozen collection of exactly 15 approved native-frequency series."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    registry_version: str = Field(min_length=1)
    description: str = Field(min_length=1)
    period_start: date
    period_end: date
    vintage_policy: Literal["release_aware_latest_vintage"]
    entries: tuple[MacroFeatureSpec, ...]

    @model_validator(mode="after")
    def frozen_mvp_shape_is_valid(self) -> MacroRegistry:
        ids = [entry.series_id for entry in self.entries]
        if len(ids) != len(set(ids)):
            duplicates = sorted(series_id for series_id, count in Counter(ids).items() if count > 1)
            raise ValueError(f"duplicate series_id values: {duplicates}")
        if self.period_start > self.period_end:
            raise ValueError("period_start must be on or before period_end")
        if len(self.entries) != 15:
            raise ValueError(f"Macro MVP must contain exactly 15 entries; got {len(self.entries)}")
        if any(not entry.enabled for entry in self.entries):
            raise ValueError("all 15 frozen Macro MVP entries must be enabled")
        group_counts = Counter(entry.sector_scope for entry in self.entries)
        expected_groups = {"global": 5, "Energy": 5, "Utilities": 5}
        if group_counts != expected_groups:
            raise ValueError(f"Macro MVP group counts must be 5/5/5; got {dict(group_counts)}")
        counts = Counter(entry.native_frequency for entry in self.entries)
        expected = {
            NativeFrequency.WEEKLY: 4,
            NativeFrequency.MONTHLY: 9,
            NativeFrequency.QUARTERLY: 2,
        }
        if counts != expected:
            rendered = {frequency.value: count for frequency, count in counts.items()}
            raise ValueError(f"Macro MVP frequency counts must be 4/9/2; got {rendered}")
        if NativeFrequency.DAILY in counts:
            raise ValueError("daily series are forbidden in the native Macro MVP")
        if any(entry.vintage_policy != self.vintage_policy for entry in self.entries):
            raise ValueError("all entries must use the registry vintage_policy")
        return self

    @property
    def enabled_entries(self) -> tuple[MacroFeatureSpec, ...]:
        return tuple(entry for entry in self.entries if entry.enabled)

    @property
    def blocked_entries(self) -> tuple[MacroFeatureSpec, ...]:
        return tuple(entry for entry in self.entries if not entry.enabled)

    def by_id(self) -> dict[str, MacroFeatureSpec]:
        return {entry.series_id: entry for entry in self.entries}


def load_macro_registry(path: Path = DEFAULT_MACRO_REGISTRY_PATH) -> MacroRegistry:
    """Load the registry without resolving credentials or touching source data."""

    if not path.is_file():
        raise RegistryError(f"macro registry does not exist: {path}")
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise RegistryError(f"cannot read macro registry {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise RegistryError(f"macro registry root must be a mapping: {path}")
    return MacroRegistry.model_validate(payload)


def macro_registry_hash(registry: MacroRegistry) -> str:
    """Hash the normalized registry deterministically."""

    canonical = json.dumps(
        registry.model_dump(mode="json"),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
