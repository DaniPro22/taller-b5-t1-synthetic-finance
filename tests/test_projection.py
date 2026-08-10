from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from synthfinance.constraints.base import (
    Anchor,
    ConstraintError,
    ConstraintMode,
    ProjectionRequest,
    TransformContext,
)
from synthfinance.constraints.projection import (
    assert_downstream_compatible,
    project,
    validate_constraint_artifacts,
)
from synthfinance.constraints.registry import load_constraint_registry


def _request(variable_id: str, *, domain: str = "fundamentals") -> ProjectionRequest:
    macro, fundamentals = load_constraint_registry()
    registry = fundamentals if domain == "fundamentals" else macro
    spec = {item.variable_id: item for item in registry.specs()}[variable_id]
    dates = (date(2020, 1, 1), date(2020, 1, 2), date(2020, 1, 3))
    return ProjectionRequest(
        values=np.array([1.0, 2.0, 3.0]),
        dates=dates,
        spec=spec,
        mode=ConstraintMode.BRIDGE,
        anchors=(
            Anchor(
                12.0,
                pd.Timestamp("2020-01-04T00:00:00Z"),
                dates[0],
                dates[-1],
                "filing",
            ),
        ),
        as_of_timestamp=pd.Timestamp("2020-01-05T00:00:00Z"),
        applicable_mask=np.ones(3, dtype=bool),
        observed_mask=np.ones(3, dtype=bool),
    )


def test_projection_preserves_raw_and_projected_in_original_float64() -> None:
    result = project(_request("net_income"))

    assert result.raw_value.tolist() == [1.0, 2.0, 3.0]
    assert result.projected_value.sum() == pytest.approx(12.0)
    assert result.raw_value.dtype == result.projected_value.dtype == np.float64
    assert result.projection_cost > 0
    assert result.lineage["calculation_space"] == "original_units"


def test_projection_inverts_model_transform_before_constraint_and_round_trips() -> None:
    request = _request("net_income")
    original = np.array([1.0, 2.0, 3.0])
    semantic = np.arcsinh(original)
    context = TransformContext("asinh", median=0.25, scale=2.0)
    model = (semantic - context.median) / context.scale
    request = replace(
        request,
        values=model,
        input_space="model",
        transform_context=context,
    )

    result = project(request)

    assert result.raw_value == pytest.approx(original)
    assert result.projected_value.sum() == pytest.approx(12.0)
    assert result.projected_model_value is not None
    recovered = np.sinh(result.projected_model_value * context.scale + context.median)
    assert recovered == pytest.approx(result.projected_value)


def test_causal_rejects_future_anchor_but_accepts_known_history() -> None:
    request = replace(_request("assets"), mode=ConstraintMode.CAUSAL)
    assert project(request).converged
    future = replace(
        request,
        anchors=(
            replace(
                request.anchors[0],
                available_at_ts=pd.Timestamp("2020-02-01T00:00:00Z"),
            ),
        ),
    )

    with pytest.raises(ConstraintError, match="future anchors"):
        project(future)


def test_bridge_is_explicitly_blocked_from_downstream() -> None:
    with pytest.raises(ConstraintError, match="forbidden downstream"):
        assert_downstream_compatible(ConstraintMode.BRIDGE)
    assert_downstream_compatible(ConstraintMode.CAUSAL)


def test_incompatible_anchors_raise_instead_of_clipping() -> None:
    request = _request("assets")
    conflict = replace(request.anchors[0], value=13.0, anchor_id="conflict")

    with pytest.raises(ConstraintError, match="incompatible anchors"):
        project(replace(request, anchors=(*request.anchors, conflict)))


def test_missing_and_not_applicable_values_are_not_projected() -> None:
    request = _request("assets")
    no_anchor = replace(
        request,
        values=np.array([-1.0, -2.0, 3.0]),
        anchors=(),
        observed_mask=np.array([False, True, True]),
        applicable_mask=np.array([True, False, True]),
    )

    result = project(no_anchor)

    assert result.projected_value.tolist() == [-1.0, -2.0, 3.0]
    assert result.lineage["missing_values_not_projected"] == 1
    assert result.lineage["not_applicable_values_not_projected"] == 1


def test_fixture_validation_writes_only_ignored_quality_outputs() -> None:
    output = Path("data/processed/constraints/test-fixture-output")
    result = validate_constraint_artifacts(output)

    assert result.quality["status"] == "CERTIFIED"
    assert result.quality["registry"]["total"] == 25
    assert result.quality["gates"]["models_trained"] == 0
    assert set(path.name for path in output.iterdir()) == {
        "constraint_quality.json",
        "constraint_manifest.json",
        "projection_fixture_results.parquet",
    }
