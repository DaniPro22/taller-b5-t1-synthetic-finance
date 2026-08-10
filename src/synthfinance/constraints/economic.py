"""Economic bounds and non-trainable accounting diagnostics."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from synthfinance.constraints.base import ConstraintSpec


def apply_explicit_bounds(
    values: np.ndarray,
    spec: ConstraintSpec,
    eligible: np.ndarray,
) -> tuple[np.ndarray, tuple[str, ...]]:
    """Apply declared bounds visibly; returning warning IDs prevents silent clipping."""

    projected = np.asarray(values, dtype="float64").copy()
    warnings: list[str] = []
    if spec.lower_bound is not None:
        violations = eligible & (projected < spec.lower_bound)
        if violations.any():
            projected[violations] = spec.lower_bound
            warnings.append("explicit_lower_bound_projection")
    if spec.upper_bound is not None:
        violations = eligible & (projected > spec.upper_bound)
        if violations.any():
            projected[violations] = spec.upper_bound
            warnings.append("explicit_upper_bound_projection")
    return projected, tuple(warnings)


def bound_residual(values: np.ndarray, spec: ConstraintSpec, eligible: np.ndarray) -> float:
    violations = [0.0]
    if spec.lower_bound is not None and eligible.any():
        violations.append(float(np.maximum(spec.lower_bound - values[eligible], 0).max()))
    if spec.upper_bound is not None and eligible.any():
        violations.append(float(np.maximum(values[eligible] - spec.upper_bound, 0).max()))
    return max(violations)


@dataclass(frozen=True)
class ImpliedLiabilitiesDiagnostic:
    implied_liabilities: float | None
    warning: str | None
    trainable: bool = False
    modifies_inputs: bool = False
    hard_constraint: bool = False


def diagnose_implied_liabilities(
    assets: float | None,
    equity: float | None,
    *,
    extreme_ratio: float = 10.0,
) -> ImpliedLiabilitiesDiagnostic:
    """Compute assets-equity for audit only; never enforce the tautological identity."""

    if assets is None or equity is None or not np.isfinite([assets, equity]).all():
        return ImpliedLiabilitiesDiagnostic(None, "missing_assets_or_equity")
    implied = float(assets - equity)
    warning = None
    if implied < 0:
        warning = "negative_implied_liabilities"
    elif abs(implied) > extreme_ratio * max(1.0, abs(float(assets))):
        warning = "extreme_implied_liabilities"
    return ImpliedLiabilitiesDiagnostic(implied, warning)
