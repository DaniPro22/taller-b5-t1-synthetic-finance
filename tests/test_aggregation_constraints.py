from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from synthfinance.constraints.aggregation import assert_civil_calendar
from synthfinance.constraints.base import (
    Anchor,
    ConstraintError,
    ConstraintMode,
    ProjectionRequest,
)
from synthfinance.constraints.projection import project
from synthfinance.constraints.registry import load_constraint_registry


def _request(variable_id: str, target: float) -> ProjectionRequest:
    macro, _ = load_constraint_registry()
    spec = {item.variable_id: item for item in macro.specs()}[variable_id]
    dates = (date(2020, 1, 1), date(2020, 1, 2), date(2020, 1, 3))
    return ProjectionRequest(
        values=np.array([1.0, 2.0, 3.0]),
        dates=dates,
        spec=spec,
        mode=ConstraintMode.BRIDGE,
        anchors=(
            Anchor(
                target,
                pd.Timestamp("2020-02-01T00:00:00Z"),
                dates[0],
                dates[-1],
                "official",
            ),
        ),
        as_of_timestamp=pd.Timestamp("2020-01-03T23:59:59Z"),
        applicable_mask=np.ones(3, dtype=bool),
        observed_mask=np.ones(3, dtype=bool),
    )


def test_flow_sum_projects_over_all_civil_days() -> None:
    result = project(_request("retail_electricity_sales", 12.0))

    assert result.projected_value.dtype == np.float64
    assert result.projected_value.sum() == pytest.approx(12.0)
    assert result.projected_residual <= result.tolerance


def test_flow_average_is_not_fictitiously_applied_to_reference_index() -> None:
    averaged = project(_request("average_retail_electricity_price", 4.0))
    referenced = project(_request("core_cpi", 4.0))

    assert averaged.projected_value.mean() == pytest.approx(4.0)
    assert referenced.projected_value[-1] == pytest.approx(4.0)
    assert referenced.projected_value[:2].tolist() == [1.0, 2.0]


def test_stock_endpoint_does_not_force_constancy_between_anchors() -> None:
    result = project(_request("commercial_crude_stocks_ex_spr_lease", 9.0))

    assert result.projected_value.tolist() == [1.0, 2.0, 9.0]


def test_non_civil_or_incomplete_calendar_is_rejected() -> None:
    with pytest.raises(ConstraintError, match="consecutive civil days"):
        assert_civil_calendar((date(2020, 1, 1), date(2020, 1, 3)))


def test_flow_projection_rejects_missing_day() -> None:
    request = _request("retail_electricity_sales", 12.0)
    request = ProjectionRequest(
        **{**request.__dict__, "observed_mask": np.array([True, False, True])}
    )

    with pytest.raises(ConstraintError, match="missing or non-applicable"):
        project(request)
