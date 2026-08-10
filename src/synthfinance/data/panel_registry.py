"""Frozen contract for the Phase 6 original point-in-time panel."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from synthfinance.settings import PROJECT_ROOT

DEFAULT_PANEL_REGISTRY_PATH = PROJECT_ROOT / "configs" / "data" / "panel_original.yaml"


class PanelRegistryError(ValueError):
    """Raised when the frozen panel contract is missing or inconsistent."""


class PanelInputs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    macro_root: Path
    fundamentals_root: Path
    market_root: Path
    macro_manifest: str
    fundamentals_manifest: str
    market_manifest: str


class PanelOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    root: Path
    panel: str
    quality: str
    manifest: str
    column_dictionary: str
    sample: Path


class AsofPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    availability_predicate: Literal["available_at_ts <= decision_timestamp"]
    macro_selection: Literal["latest_available_publication"]
    fundamentals_period_selection: Literal["latest_period_end_available"]
    fundamentals_version_tiebreak: tuple[
        Literal["available_at_ts"], Literal["version_number"], Literal["accession_number"]
    ]
    staleness_unit: Literal["calendar_days"]
    event_flag_policy: Literal["first_decision_after_publication"]
    carry_state_without_imputation: Literal[True]


class PanelRoles(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    targets: Literal["label"]
    raw_price_levels: Literal["trace_only"]
    adjusted_price_levels: Literal["trace_only"]
    macro_state: Literal["feature"]
    fundamental_state: Literal["feature"]
    identifiers: Literal["identifier"]
    lineage: Literal["lineage"]


class SectorPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    global_applies_to: tuple[Literal["Energy", "Utilities"], ...]
    Energy_applies_to: tuple[Literal["Energy"], ...]
    Utilities_applies_to: tuple[Literal["Utilities"], ...]
    opposite_sector_values: None
    opposite_sector_applicable_mask: Literal[0]


class ProhibitedOperations(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scaling: Literal[True]
    transformations: Literal[True]
    windows: Literal[True]
    imputation: Literal[True]
    interpolation: Literal[True]
    masked_benchmark: Literal[True]
    synthetic_generation: Literal[True]
    downstream_training: Literal[True]


class PanelRegistry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    registry_version: str
    status: Literal["frozen"]
    description: str
    period_start: date
    period_end: date
    expected_sessions: int = Field(gt=0)
    expected_tickers: Literal[12]
    expected_rows: Literal[48468]
    expected_invalid_targets: Literal[720]
    inputs: PanelInputs
    output: PanelOutput
    asof_policy: AsofPolicy
    roles: PanelRoles
    sector_policy: SectorPolicy
    prohibited: ProhibitedOperations

    @model_validator(mode="after")
    def cardinality_is_consistent(self) -> PanelRegistry:
        if self.expected_sessions * self.expected_tickers != self.expected_rows:
            raise ValueError("expected rows must equal sessions multiplied by tickers")
        if self.period_start >= self.period_end:
            raise ValueError("panel period_start must precede period_end")
        if set(self.sector_policy.global_applies_to) != {"Energy", "Utilities"}:
            raise ValueError("global macro must apply to both frozen sectors")
        return self


def load_panel_registry(path: Path = DEFAULT_PANEL_REGISTRY_PATH) -> PanelRegistry:
    """Load and validate the frozen Phase 6 registry."""

    if not path.is_file():
        raise PanelRegistryError(f"panel registry does not exist: {path}")
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise PanelRegistryError(f"cannot read panel registry {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise PanelRegistryError("panel registry root must be a mapping")
    return PanelRegistry.model_validate(payload)


def panel_registry_hash(registry: PanelRegistry) -> str:
    payload = registry.model_dump(mode="json")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
