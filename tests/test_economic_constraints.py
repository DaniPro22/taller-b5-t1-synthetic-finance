from __future__ import annotations

import numpy as np

from synthfinance.constraints.economic import (
    apply_explicit_bounds,
    diagnose_implied_liabilities,
)
from synthfinance.constraints.registry import load_constraint_registry


def test_bounds_exist_only_where_frozen_semantics_support_them() -> None:
    macro, fundamentals = load_constraint_registry()
    fundamental = {item.variable_id: item for item in fundamentals.specs()}

    for variable_id in ("equity", "net_income", "operating_cash_flow", "capex"):
        assert fundamental[variable_id].lower_bound is None
        assert fundamental[variable_id].upper_bound is None
    assert fundamental["assets"].lower_bound == 0.0
    assert fundamental["revenue"].lower_bound == 0.0
    ratio = {item.variable_id: item for item in macro.specs()}["utilities_value_added_share_gdp"]
    assert (ratio.lower_bound, ratio.upper_bound) == (0.0, 100.0)


def test_explicit_bound_projection_is_audited_not_silent() -> None:
    _, fundamentals = load_constraint_registry()
    assets = {item.variable_id: item for item in fundamentals.specs()}["assets"]

    projected, warnings = apply_explicit_bounds(
        np.array([-1.0, 2.0]), assets, np.array([True, True])
    )

    assert projected.tolist() == [0.0, 2.0]
    assert warnings == ("explicit_lower_bound_projection",)


def test_capex_negative_is_preserved_without_absolute_value() -> None:
    _, fundamentals = load_constraint_registry()
    capex = {item.variable_id: item for item in fundamentals.specs()}["capex"]

    projected, warnings = apply_explicit_bounds(
        np.array([-10.0, -20.0]), capex, np.array([True, True])
    )

    assert projected.tolist() == [-10.0, -20.0]
    assert warnings == ()


def test_implied_liabilities_is_diagnostic_not_constraint_or_feature() -> None:
    result = diagnose_implied_liabilities(100.0, 40.0)

    assert result.implied_liabilities == 60.0
    assert result.trainable is False
    assert result.modifies_inputs is False
    assert result.hard_constraint is False
    assert diagnose_implied_liabilities(10.0, 20.0).warning == "negative_implied_liabilities"
