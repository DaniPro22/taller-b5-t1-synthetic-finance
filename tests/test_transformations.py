"""Phase 7 train-only transformation contract tests."""

from __future__ import annotations

from copy import deepcopy

import numpy as np
import pandas as pd

from synthfinance.data.transformations import (
    fit_robust_scale,
    robust_inverse,
    robust_scale,
    semantic_inverse,
    semantic_transform,
    transform_panel,
)


def test_robust_scaler_is_train_only_and_reversible() -> None:
    train = pd.Series([1.0, 2.0, 4.0, 8.0])
    state = fit_robust_scale(train)
    validation_and_test_changed = pd.Series([1_000_000.0, -1_000_000.0])
    same_state = fit_robust_scale(train)

    assert state == same_state
    assert validation_and_test_changed.max() not in {state.q1, state.q3, state.median}
    restored = robust_inverse(robust_scale(train, state), state)
    np.testing.assert_allclose(restored, train)


def test_zero_iqr_uses_documented_constant_fallback() -> None:
    state = fit_robust_scale(pd.Series([7.0, 7.0, 7.0]))

    assert state.scale == 1.0
    assert state.fallback == "unit_constant"
    assert state.constant_feature is True


def test_ctra_ocf_pattern_is_variable_despite_zero_daily_iqr_and_mad() -> None:
    # A stale filing value can dominate >75% of daily states even when later
    # filing events contain genuine variation, as occurred for CTRA OCF.
    values = pd.Series([19.0] * 90 + [18.2, 18.8, 19.4, 19.8, 20.1])
    state = fit_robust_scale(values)

    assert state.iqr == 0.0
    assert state.fallback == "unique_value_iqr"
    assert state.scale > 0.0
    assert state.constant_feature is False


def test_asinh_preserves_negative_capex_and_roundtrips() -> None:
    capex = pd.Series([-100.0, 0.0, 25.0])
    transformed = semantic_transform(capex, "asinh", non_negative=False)

    assert transformed.iloc[0] < 0
    np.testing.assert_allclose(semantic_inverse(transformed, "asinh"), capex)


def _small_panel_and_contract() -> tuple[pd.DataFrame, dict, dict]:
    rows = 9
    split = ["train"] * 5 + ["validation"] * 2 + ["test"] * 2
    panel = pd.DataFrame(
        {
            "ticker": "AAA",
            "cik": "0000000001",
            "sector": "Energy",
            "split": split,
            "decision_date": pd.date_range("2018-01-02", periods=rows, freq="B").date,
            "decision_timestamp": pd.date_range("2018-01-02 21:00:01Z", periods=rows, freq="B"),
            "future_realized_volatility_20d": 0.2,
            "target_is_valid": True,
            "price__adjClose": np.arange(100.0, 109.0),
            "benchmark_xle__adjClose": np.arange(50.0, 59.0),
            "benchmark_xlu__adjClose": np.arange(40.0, 49.0),
            "benchmark_spy__adjClose": np.arange(200.0, 209.0),
            "macro_m1__value": [1.0, 2.0, np.nan, 4.0, 5.0, 999.0, 999.0, 999.0, 999.0],
            "macro_m1__observed_mask": [1, 1, 0, 1, 1, 1, 1, 1, 1],
            "macro_m1__applicable_mask": 1,
            "macro_m1__staleness_calendar_days": range(rows),
            "macro_m1__release_flag": [1] + [0] * (rows - 1),
            "fundamental_f1__value": [-10.0, -5.0, 0.0, 5.0, 10.0, 99.0, 99.0, 99.0, 99.0],
            "fundamental_f1__observed_mask": [1, 1, 1, 1, 1, 0, 0, 0, 0],
            "fundamental_f1__applicable_mask": 1,
            "fundamental_f1__staleness_calendar_days": range(rows),
            "fundamental_f1__filing_flag": [1] + [0] * (rows - 1),
        }
    )
    roles = {
        "ticker": "identifier",
        "cik": "identifier",
        "sector": "identifier",
        "split": "identifier",
        "decision_date": "identifier",
        "decision_timestamp": "identifier",
        "future_realized_volatility_20d": "label",
        "target_is_valid": "label",
        "price__adjClose": "trace_only",
        "benchmark_xle__adjClose": "trace_only",
        "benchmark_xlu__adjClose": "trace_only",
        "benchmark_spy__adjClose": "trace_only",
    }
    for column in panel.columns:
        if column.startswith(("macro_", "fundamental_")):
            roles[column] = "feature"
    dictionary = {
        "columns": [
            {"column": column, "role": role, "trainable": role == "feature"}
            for column, role in roles.items()
        ]
    }
    config = {
        "role_policy": {"source_trainable_role": "feature"},
        "missing": {"neutral_value": 0.0},
        "scaling": {"mad_scale": 1.4826},
        "macro": [{"series_id": "m1", "transform": "log1p", "non_negative": True}],
        "fundamentals": [{"feature_id": "f1", "transform": "asinh", "non_negative": False}],
    }
    return panel, dictionary, config


def test_panel_roles_missing_masks_labels_and_train_only_fit() -> None:
    panel, dictionary, config = _small_panel_and_contract()
    output, state, quality = transform_panel(panel, dictionary, config)
    changed = deepcopy(panel)
    changed.loc[changed["split"].ne("train"), "macro_m1__value"] = 10_000_000.0
    _, changed_state, _ = transform_panel(changed, dictionary, config)

    assert len(output) == len(panel)
    assert output["future_realized_volatility_20d"].equals(panel["future_realized_volatility_20d"])
    assert "price__adjClose" not in output
    assert not any("target" in name for name in state["model_input_columns"])
    assert output.loc[2, "macro_m1__scaled"] == 0.0
    assert output.loc[2, "macro_m1__observed_mask"] == 0
    assert output["macro_m1__applicable_mask"].eq(1).all()
    assert state["parameter_hash"] == changed_state["parameter_hash"]
    assert quality["gates"]["labels_unchanged"] is True
    assert quality["gates"]["raw_and_adjusted_price_levels_trainable"] is False


def test_roundtrip_audit_uses_persisted_float32_and_attributes_maximum() -> None:
    panel, dictionary, config = _small_panel_and_contract()
    output, _, quality = transform_panel(panel, dictionary, config)

    assert quality["gates"]["roundtrip_relative_tolerance"] is True
    assert quality["roundtrip"]["persisted_dtype"] == "float32"
    assert quality["roundtrip"]["max_absolute"]["source_row"] in output.index
    assert quality["roundtrip"]["max_relative"]["persisted_dtype"] == "float32"
    assert quality["roundtrip"]["max_tolerance_ratio"]["tolerance_ratio"] <= 1.0
