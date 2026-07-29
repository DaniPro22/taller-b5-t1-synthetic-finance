"""Validated and frozen feature registry for the low-frequency Macro MVP."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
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
        return self


class MacroRegistry(BaseModel):
    """Frozen collection of exactly seven weekly, nine monthly and two quarterly series."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    registry_version: str = Field(min_length=1)
    description: str = Field(min_length=1)
    entries: tuple[MacroFeatureSpec, ...]

    @model_validator(mode="after")
    def frozen_mvp_shape_is_valid(self) -> MacroRegistry:
        ids = [entry.series_id for entry in self.entries]
        if len(ids) != len(set(ids)):
            duplicates = sorted(series_id for series_id, count in Counter(ids).items() if count > 1)
            raise ValueError(f"duplicate series_id values: {duplicates}")
        if len(self.entries) != 18:
            raise ValueError(f"Macro MVP must contain exactly 18 entries; got {len(self.entries)}")
        counts = Counter(entry.native_frequency for entry in self.entries)
        expected = {
            NativeFrequency.WEEKLY: 7,
            NativeFrequency.MONTHLY: 9,
            NativeFrequency.QUARTERLY: 2,
        }
        if counts != expected:
            rendered = {frequency.value: count for frequency, count in counts.items()}
            raise ValueError(f"Macro MVP frequency counts must be 7/9/2; got {rendered}")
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
