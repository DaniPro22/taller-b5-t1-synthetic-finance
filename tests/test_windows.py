"""Deterministic split and embargo-safe window index tests."""

from __future__ import annotations

import pandas as pd
import pytest

from synthfinance.data.splits import load_split_config
from synthfinance.data.windows import (
    WindowBuildError,
    build_window_index,
    validate_window_index_integrity,
)


def _panel() -> pd.DataFrame:
    dates = list(pd.bdate_range("2018-01-01", "2018-12-31"))
    dates += list(pd.bdate_range("2019-01-01", "2019-12-31"))
    dates += list(pd.bdate_range("2022-01-03", "2022-12-30"))
    split = ["train"] * 261 + ["validation"] * 261 + ["test"] * 260
    return pd.DataFrame(
        {
            "ticker": "AAA",
            "decision_date": [value.date() for value in dates],
            "decision_timestamp": pd.to_datetime(dates, utc=True) + pd.Timedelta(hours=21),
            "split": split,
            "target_is_valid": [True] * (len(dates) - 20) + [False] * 20,
            "future_realized_volatility_20d": 0.2,
            "future_total_return_20d": 0.1,
        }
    )


def test_generative_windows_are_deterministic_split_safe_and_unpadded() -> None:
    panel = _panel()
    kwargs = {
        "split_config_path": __import__("pathlib").Path("configs/splits/default.yaml"),
        "lookback": 252,
        "stride": 20,
        "require_target_valid": False,
        "input_hash": "input",
        "config_hash": "config",
        "kind": "generative",
    }
    first, quality = build_window_index(panel, **kwargs)
    second, _ = build_window_index(panel, **kwargs)

    pd.testing.assert_frame_equal(first, second)
    assert first["lookback_sessions"].eq(252).all()
    assert first["stride"].eq(20).all()
    assert quality["split_crossings"] == 0
    assert quality["embargo_violations"] == 0
    assert quality["embargo_rows_excluded"] == 40


def test_downstream_requires_valid_endpoint_and_keeps_labels_external() -> None:
    index, quality = build_window_index(
        _panel(),
        split_config_path=__import__("pathlib").Path("configs/splits/default.yaml"),
        lookback=60,
        stride=1,
        require_target_valid=True,
        input_hash="input",
        config_hash="config",
        kind="downstream",
    )

    assert index["target_is_valid"].all()
    assert index["lookback_sessions"].eq(60).all()
    assert index["stride"].eq(1).all()
    assert quality["invalid_target_endpoints"] == 20
    assert "target" not in {"input_hash", "config_hash"}


def test_computed_window_gate_rejects_a_cross_split_index() -> None:
    invalid = pd.DataFrame(
        {
            "start_date": [pd.Timestamp("2018-12-31")],
            "end_date": [pd.Timestamp("2019-02-01")],
            "split": ["train"],
        }
    )
    with pytest.raises(WindowBuildError, match="split_crossings=1"):
        validate_window_index_integrity(
            invalid,
            split_config=load_split_config(),
            embargoed=set(),
            kind="adversarial",
        )
