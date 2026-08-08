"""Closed-form civil-calendar aggregation constraints."""

from __future__ import annotations

from datetime import date, timedelta
from itertools import pairwise

import numpy as np

from synthfinance.constraints.base import Anchor, ConstraintError, ConstraintSpec, ConstraintType


def assert_civil_calendar(dates: tuple[date, ...]) -> None:
    if not dates or len(set(dates)) != len(dates):
        raise ConstraintError("projection dates must be non-empty and unique")
    if tuple(sorted(dates)) != dates:
        raise ConstraintError("projection dates must be sorted")
    if any(right - left != timedelta(days=1) for left, right in pairwise(dates)):
        raise ConstraintError("aggregation trajectories must use consecutive civil days")


def anchor_indices(dates: tuple[date, ...], anchor: Anchor) -> np.ndarray:
    return np.asarray(
        [anchor.reference_start <= item <= anchor.reference_end for item in dates], dtype=bool
    )


def equality_residual(
    values: np.ndarray,
    dates: tuple[date, ...],
    spec: ConstraintSpec,
    anchor: Anchor,
) -> float:
    mask = anchor_indices(dates, anchor)
    if not mask.any():
        return 0.0
    selected = values[mask]
    if spec.constraint_type is ConstraintType.FLOW_SUM:
        actual = float(selected.sum())
    elif spec.constraint_type is ConstraintType.FLOW_AVERAGE:
        actual = float(selected.mean())
    else:
        try:
            index = dates.index(anchor.reference_end)
        except ValueError as exc:
            raise ConstraintError(
                "endpoint/reference anchor date is absent from trajectory"
            ) from exc
        actual = float(values[index])
    return actual - float(anchor.value)


def project_sum_with_bounds(
    values: np.ndarray,
    target: float,
    lower: float | None,
    upper: float | None,
) -> np.ndarray:
    """Euclidean projection onto a bounded sum hyperplane by active-set bisection."""

    values = np.asarray(values, dtype="float64")
    count = len(values)
    minimum = -np.inf if lower is None else lower * count
    maximum = np.inf if upper is None else upper * count
    if target < minimum or target > maximum:
        raise ConstraintError("anchor is incompatible with configured bounds")
    if lower is None and upper is None:
        return values + (target - float(values.sum())) / count
    low_shift = -1.0
    high_shift = 1.0

    def shifted_sum(shift: float) -> float:
        candidate = values + shift
        if lower is not None:
            candidate = np.maximum(candidate, lower)
        if upper is not None:
            candidate = np.minimum(candidate, upper)
        return float(candidate.sum())

    while shifted_sum(low_shift) > target:
        low_shift *= 2.0
    while shifted_sum(high_shift) < target:
        high_shift *= 2.0
    for _ in range(100):
        midpoint = (low_shift + high_shift) / 2.0
        if shifted_sum(midpoint) < target:
            low_shift = midpoint
        else:
            high_shift = midpoint
    projected = values + (low_shift + high_shift) / 2.0
    if lower is not None:
        projected = np.maximum(projected, lower)
    if upper is not None:
        projected = np.minimum(projected, upper)
    return projected.astype("float64")


def project_anchor(
    values: np.ndarray,
    dates: tuple[date, ...],
    spec: ConstraintSpec,
    anchor: Anchor,
    eligible: np.ndarray,
) -> np.ndarray:
    projected = values.copy()
    period = anchor_indices(dates, anchor)
    if not period.any():
        return projected
    if spec.constraint_type in {ConstraintType.FLOW_SUM, ConstraintType.FLOW_AVERAGE}:
        if not np.all(eligible[period]):
            raise ConstraintError("aggregation cannot project missing or non-applicable days")
        target = float(anchor.value)
        if spec.constraint_type is ConstraintType.FLOW_AVERAGE:
            target *= int(period.sum())
        projected[period] = project_sum_with_bounds(
            projected[period], target, spec.lower_bound, spec.upper_bound
        )
        return projected
    try:
        index = dates.index(anchor.reference_end)
    except ValueError as exc:
        raise ConstraintError("endpoint/reference anchor date is absent from trajectory") from exc
    if not eligible[index]:
        raise ConstraintError("endpoint/reference cannot project a missing or non-applicable value")
    if spec.lower_bound is not None and anchor.value < spec.lower_bound:
        raise ConstraintError("anchor is below the configured bound")
    if spec.upper_bound is not None and anchor.value > spec.upper_bound:
        raise ConstraintError("anchor is above the configured bound")
    projected[index] = float(anchor.value)
    return projected
