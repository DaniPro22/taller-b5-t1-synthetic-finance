"""Tests for deterministic, split-safe common materialization."""

from __future__ import annotations

import pandas as pd
import pytest

from synthfinance.models.contracts import CalendarId, GenerationMode, ModelContractError
from synthfinance.models.materialization import (
    align_civil_to_market,
    align_market_to_civil,
    materialize_windows,
)
from synthfinance.models.validation import contract_fixture


def test_materialization_is_deterministic_and_preserves_feature_order() -> None:
    panel, index, source_hash = contract_fixture()
    first = materialize_windows(
        panel,
        index,
        source_manifest_hash=source_hash,
        calendar_id=CalendarId.XNYS,
        mode=GenerationMode.CAUSAL,
    )
    second = materialize_windows(
        panel,
        index,
        source_manifest_hash=source_hash,
        calendar_id=CalendarId.XNYS,
        mode=GenerationMode.CAUSAL,
    )
    assert first.content_hash() == second.content_hash()
    assert first.input_feature_names == second.input_feature_names
    assert first.generated_feature_names == second.generated_feature_names
    assert first.generated_feature_indices == tuple(range(25))


def test_materialization_interprets_phase7_canonical_row_order() -> None:
    panel, index, source_hash = contract_fixture()
    shuffled = panel.iloc[[3, 0, 5, 1, 4, 2]].reset_index(drop=True)
    batch = materialize_windows(
        shuffled,
        index,
        source_manifest_hash=source_hash,
        calendar_id=CalendarId.XNYS,
        mode=GenerationMode.CAUSAL,
    )
    assert batch.window_ids == ("fixture-window-0", "fixture-window-1")
    assert batch.timestamps[0, 0] < batch.timestamps[0, -1]


def test_materializer_rejects_split_crossing_and_test_fit() -> None:
    panel, index, source_hash = contract_fixture()
    panel.loc[2, "split"] = "validation"
    with pytest.raises(ModelContractError, match="cross chronological splits"):
        materialize_windows(
            panel,
            index.iloc[[0]],
            source_manifest_hash=source_hash,
            calendar_id=CalendarId.XNYS,
            mode=GenerationMode.CAUSAL,
        )
    panel, index, source_hash = contract_fixture()
    panel["split"] = "test"
    index["split"] = "test"
    with pytest.raises(ModelContractError, match="cannot load test"):
        materialize_windows(
            panel,
            index,
            source_manifest_hash=source_hash,
            calendar_id=CalendarId.XNYS,
            mode=GenerationMode.CAUSAL,
            for_fit=True,
        )


def test_materializer_validates_hash_and_requires_civil_timestamp() -> None:
    panel, index, source_hash = contract_fixture()
    with pytest.raises(ModelContractError, match="input hash"):
        materialize_windows(
            panel,
            index,
            source_manifest_hash="f" * 64,
            calendar_id=CalendarId.XNYS,
            mode=GenerationMode.CAUSAL,
        )
    panel_without_civil = panel.drop(columns="timestamp")
    with pytest.raises(ModelContractError, match="requires panel column timestamp"):
        materialize_windows(
            panel_without_civil,
            index,
            source_manifest_hash=source_hash,
            calendar_id=CalendarId.CIVIL_DAILY,
            mode=GenerationMode.CAUSAL,
        )


def test_civil_to_market_alignment_is_backward_only() -> None:
    civil = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(["2025-01-01T23:00Z", "2025-01-02T23:00Z"]),
            "value": [1.0, 2.0],
        }
    )
    market = pd.Series(pd.to_datetime(["2025-01-02T21:00Z", "2025-01-03T21:00Z"]))
    aligned = align_civil_to_market(civil, market)
    assert aligned["value"].tolist() == [1.0, 2.0]
    assert (aligned["timestamp"] <= aligned["market_timestamp"]).all()


def _feature_specific_market_fixture() -> tuple[pd.DataFrame, pd.Series]:
    market = pd.DataFrame(
        {
            "market_timestamp": pd.to_datetime(
                [
                    "2025-01-01T21:00Z",
                    "2025-01-02T21:00Z",
                    "2025-01-03T21:00Z",
                    "2025-01-06T21:00Z",
                    "2025-01-07T21:00Z",
                ]
            ),
            "log_return": [0.0, 0.01, 0.0, 0.0, -0.02],
            "observed_mask": [0, 1, 0, 0, 1],
        }
    )
    civil = pd.Series(pd.date_range("2025-01-01T23:59:59Z", periods=7, freq="D"))
    return market, civil


def test_market_to_civil_alignment_uses_last_valid_feature_observation() -> None:
    market, civil = _feature_specific_market_fixture()
    aligned = align_market_to_civil(
        market,
        civil,
        value_column="log_return",
        observed_mask_column="observed_mask",
    )

    assert aligned["log_return"].tolist() == [0.0, 0.01, 0.01, 0.01, 0.01, 0.01, -0.02]
    assert aligned["observed_mask"].tolist() == [0, 1, 1, 1, 1, 1, 1]
    assert aligned["market_new_observation_flag"].tolist() == [0, 1, 0, 0, 0, 0, 1]
    assert aligned["staleness_calendar_days"].tolist() == [0.0, 0.0, 1.0, 2.0, 3.0, 4.0, 0.0]
    known = aligned["market_timestamp"].notna()
    assert (aligned.loc[known, "market_timestamp"] <= aligned.loc[known, "civil_timestamp"]).all()


def test_market_to_civil_alignment_is_feature_specific_and_deterministic() -> None:
    market, civil = _feature_specific_market_fixture()
    market["spy_return"] = [0.0, 0.02, 0.03, 0.04, -0.01]
    market["spy_observed_mask"] = [0, 1, 1, 1, 1]

    own = align_market_to_civil(
        market,
        civil,
        value_column="log_return",
        observed_mask_column="observed_mask",
    )
    spy = align_market_to_civil(
        market,
        civil,
        value_column="spy_return",
        observed_mask_column="spy_observed_mask",
    )
    repeated = align_market_to_civil(
        market,
        civil,
        value_column="log_return",
        observed_mask_column="observed_mask",
    )

    assert own["log_return"].iloc[2] == 0.01
    assert own["market_new_observation_flag"].iloc[2] == 0
    assert spy["spy_return"].iloc[2] == 0.03
    assert spy["market_new_observation_flag"].iloc[2] == 1
    pd.testing.assert_frame_equal(own, repeated)


@pytest.mark.parametrize(
    "value_column",
    [
        "market_own_log_return__scaled",
        "market_spy_log_return__scaled",
        "market_sector_etf_log_return__scaled",
    ],
)
def test_each_market_feature_carries_over_weekend_and_holiday(value_column: str) -> None:
    observed_column = f"{value_column.removesuffix('__scaled')}__observed_mask"
    market = pd.DataFrame(
        {
            "market_timestamp": pd.to_datetime(["2025-01-17T21:00:00Z"]),
            value_column: [0.015],
            observed_column: [1],
        }
    )
    civil = pd.Series(
        pd.to_datetime(
            [
                "2025-01-17T23:59:59Z",
                "2025-01-18T23:59:59Z",
                "2025-01-19T23:59:59Z",
                "2025-01-20T23:59:59Z",  # Martin Luther King Jr. Day (XNYS holiday).
            ]
        )
    )

    aligned = align_market_to_civil(
        market,
        civil,
        value_column=value_column,
        observed_mask_column=observed_column,
    )

    assert aligned[value_column].tolist() == [0.015] * 4
    assert aligned[observed_column].tolist() == [1] * 4
    assert aligned["market_new_observation_flag"].tolist() == [1, 0, 0, 0]
    assert aligned["staleness_calendar_days"].tolist() == [0.0, 1.0, 2.0, 3.0]
