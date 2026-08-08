"""Typed contracts shared by constraint registries and projections."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any

import numpy as np
import pandas as pd


class ConstraintError(ValueError):
    """Raised when a constraint request is invalid or incompatible."""


class ConstraintMode(StrEnum):
    BRIDGE = "bridge_reconstruction"
    CAUSAL = "causal_nowcast"


class ConstraintType(StrEnum):
    STOCK_ENDPOINT = "stock_endpoint"
    FLOW_SUM = "flow_sum"
    FLOW_AVERAGE = "flow_average"
    REFERENCE_VALUE = "reference_value"


@dataclass(frozen=True)
class ConstraintSpec:
    variable_id: str
    domain: str
    constraint_type: ConstraintType
    unit: str
    transform: str
    lower_bound: float | None
    upper_bound: float | None
    abs_tol: float
    rel_tol: float
    source_resolution: str
    justification: str
    calendar: str = "calendar_day"

    def tolerance(self, anchor: float) -> float:
        return float(self.abs_tol + self.rel_tol * max(1.0, abs(float(anchor))))


@dataclass(frozen=True)
class Anchor:
    value: float
    available_at_ts: pd.Timestamp
    reference_start: date
    reference_end: date
    anchor_id: str

    def available_utc(self) -> pd.Timestamp:
        stamp = pd.Timestamp(self.available_at_ts)
        if stamp.tzinfo is None:
            raise ConstraintError("anchor available_at_ts must be timezone-aware")
        return stamp.tz_convert("UTC")


@dataclass(frozen=True)
class TransformContext:
    semantic_transform: str
    median: float
    scale: float

    def __post_init__(self) -> None:
        if not np.isfinite(self.scale) or self.scale <= 0:
            raise ConstraintError("transform scale must be finite and positive")


@dataclass(frozen=True)
class ProjectionRequest:
    values: np.ndarray
    dates: tuple[date, ...]
    spec: ConstraintSpec
    mode: ConstraintMode
    anchors: tuple[Anchor, ...]
    as_of_timestamp: pd.Timestamp
    applicable_mask: np.ndarray
    observed_mask: np.ndarray
    input_space: str = "original"
    transform_context: TransformContext | None = None


@dataclass(frozen=True)
class ProjectionResult:
    raw_value: np.ndarray
    projected_value: np.ndarray
    raw_residual: float
    projected_residual: float
    projection_cost: float
    constraint_ids: tuple[str, ...]
    tolerance: float
    converged: bool
    warnings: tuple[str, ...]
    lineage: dict[str, Any]
    mode: ConstraintMode
    projected_model_value: np.ndarray | None = field(default=None)
