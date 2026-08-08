"""Exhaustive Phase 8 constraint registry and frozen-contract validation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from synthfinance.constraints.base import ConstraintSpec, ConstraintType
from synthfinance.data.fundamentals_registry import (
    DEFAULT_FUNDAMENTALS_REGISTRY_PATH,
    load_fundamentals_registry,
)
from synthfinance.data.registry import DEFAULT_MACRO_REGISTRY_PATH, load_macro_registry
from synthfinance.settings import PROJECT_ROOT

DEFAULT_MACRO_CONSTRAINTS_PATH = PROJECT_ROOT / "configs" / "constraints" / "macro.yaml"
DEFAULT_FUNDAMENTAL_CONSTRAINTS_PATH = (
    PROJECT_ROOT / "configs" / "constraints" / "fundamentals.yaml"
)
DEFAULT_PROJECTION_CONFIG_PATH = PROJECT_ROOT / "configs" / "constraints" / "projection.yaml"


class ConstraintRegistryError(ValueError):
    """Raised when a constraint registry contradicts a frozen data registry."""


class ConstraintEntryModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    variable_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    constraint_type: ConstraintType
    unit: str
    transform: Literal["identity", "log1p", "asinh"]
    lower_bound: float | None
    upper_bound: float | None
    abs_tol: float = Field(gt=0)
    rel_tol: float = Field(ge=0)
    source_resolution: str = Field(min_length=1)
    justification: str = Field(min_length=1)

    @model_validator(mode="after")
    def bounds_are_ordered(self) -> ConstraintEntryModel:
        if (
            self.lower_bound is not None
            and self.upper_bound is not None
            and self.lower_bound > self.upper_bound
        ):
            raise ValueError("lower_bound cannot exceed upper_bound")
        return self


class ConstraintRegistryModel(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    registry_version: str
    status: Literal["frozen"]
    domain: Literal["macro", "fundamentals"]
    source_registry: str
    transform_registry: str
    calendar: Literal["calendar_day"]
    entries: tuple[ConstraintEntryModel, ...]

    @model_validator(mode="after")
    def ids_are_unique(self) -> ConstraintRegistryModel:
        ids = [entry.variable_id for entry in self.entries]
        if len(ids) != len(set(ids)):
            raise ValueError("constraint variable_id values must be unique")
        return self

    def specs(self) -> tuple[ConstraintSpec, ...]:
        return tuple(
            ConstraintSpec(
                **entry.model_dump(),
                domain=self.domain,
                calendar=self.calendar,
            )
            for entry in self.entries
        )


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConstraintRegistryError(f"constraint configuration does not exist: {path}")
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise ConstraintRegistryError(
            f"cannot read constraint configuration {path}: {exc}"
        ) from exc
    if not isinstance(payload, dict):
        raise ConstraintRegistryError(f"constraint configuration root must be a mapping: {path}")
    return payload


def load_constraint_registry(
    macro_path: Path = DEFAULT_MACRO_CONSTRAINTS_PATH,
    fundamentals_path: Path = DEFAULT_FUNDAMENTAL_CONSTRAINTS_PATH,
    *,
    macro_registry_path: Path = DEFAULT_MACRO_REGISTRY_PATH,
    fundamentals_registry_path: Path = DEFAULT_FUNDAMENTALS_REGISTRY_PATH,
) -> tuple[ConstraintRegistryModel, ConstraintRegistryModel]:
    """Load both registries and prove their exact correspondence to frozen inputs."""

    macro = ConstraintRegistryModel.model_validate(_read_yaml(macro_path))
    fundamentals = ConstraintRegistryModel.model_validate(_read_yaml(fundamentals_path))
    if macro.domain != "macro" or fundamentals.domain != "fundamentals":
        raise ConstraintRegistryError("constraint registry domains are swapped or invalid")
    frozen_macro = load_macro_registry(macro_registry_path)
    frozen_fundamentals = load_fundamentals_registry(fundamentals_registry_path)
    expected_macro = {entry.series_id: entry for entry in frozen_macro.entries}
    expected_fund = frozen_fundamentals.feature_map()
    actual_macro = {entry.variable_id: entry for entry in macro.entries}
    actual_fund = {entry.variable_id: entry for entry in fundamentals.entries}
    if len(actual_macro) != 15 or set(actual_macro) != set(expected_macro):
        raise ConstraintRegistryError("macro constraints do not map exactly to the frozen 15")
    if len(actual_fund) != 10 or set(actual_fund) != set(expected_fund):
        raise ConstraintRegistryError("fundamental constraints do not map exactly to the frozen 10")
    for variable_id, item in actual_macro.items():
        source = expected_macro[variable_id]
        if item.constraint_type.value != source.aggregation_constraint or item.unit != source.unit:
            raise ConstraintRegistryError(
                f"macro constraint contradicts frozen registry for {variable_id}"
            )
    for variable_id, item in actual_fund.items():
        source = expected_fund[variable_id]
        expected_type = "stock_endpoint" if source.feature_type == "stock" else "flow_sum"
        if item.constraint_type.value != expected_type or item.unit != source.unit:
            raise ConstraintRegistryError(
                f"fundamental constraint contradicts frozen registry for {variable_id}"
            )
    if "liabilities" in actual_fund or "free_cash_flow" in actual_fund:
        raise ConstraintRegistryError("unapproved fundamental feature added to constraints")
    return macro, fundamentals


def registry_hash(*registries: ConstraintRegistryModel) -> str:
    payload = [registry.model_dump(mode="json") for registry in registries]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def load_projection_config(path: Path = DEFAULT_PROJECTION_CONFIG_PATH) -> dict[str, Any]:
    payload = _read_yaml(path)
    if payload.get("status") != "frozen" or payload.get("calendar") != "calendar_day":
        raise ConstraintRegistryError("projection policy must be frozen on calendar_day")
    calculation = payload.get("calculation", {})
    required = {
        "dtype": "float64",
        "units": "original",
        "inverse_transform_before_projection": True,
        "preserve_raw_and_projected": True,
        "silent_clipping": "forbidden",
    }
    if any(calculation.get(key) != value for key, value in required.items()):
        raise ConstraintRegistryError("projection calculation policy differs from ADR 0006")
    return payload
