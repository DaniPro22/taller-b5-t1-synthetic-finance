"""Tests for deterministic and leakage-safe point-in-time joins."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from synthfinance.data.pit import (
    PITJoinError,
    PITLeakageError,
    assert_no_pit_leakage,
    conservative_date_available_at,
    pit_asof_join,
)


def _utc(values: list[str]) -> pd.Series:
    return pd.Series(pd.to_datetime(values, utc=True))


def test_pit_join_uses_latest_available_value_by_series() -> None:
    decisions = pd.DataFrame(
        {
            "series_id": ["GDP", "GDP", "GDP"],
            "decision_timestamp": _utc(
                [
                    "2024-01-02T21:00:00Z",
                    "2024-01-03T21:00:00Z",
                    "2024-01-05T21:00:00Z",
                ]
            ),
        }
    )
    source = pd.DataFrame(
        {
            "series_id": ["GDP", "GDP"],
            "available_at_ts": _utc(["2024-01-03T13:30:00Z", "2024-01-05T22:00:00Z"]),
            "value": [1.0, 2.0],
        }
    )

    result = pit_asof_join(decisions, source, by="series_id")

    assert pd.isna(result.loc[0, "value"])
    assert result.loc[1, "value"] == 1.0
    assert result.loc[2, "value"] == 1.0
    assert_no_pit_leakage(result)


def test_pit_join_preserves_original_decision_order_and_inputs() -> None:
    decisions = pd.DataFrame(
        {
            "decision_timestamp": _utc(["2024-01-05T21:00:00Z", "2024-01-03T21:00:00Z"]),
            "row_id": [5, 3],
        }
    )
    source = pd.DataFrame(
        {
            "available_at_ts": _utc(["2024-01-03T13:30:00Z"]),
            "value": [1.0],
        }
    )
    decisions_before = decisions.copy(deep=True)
    source_before = source.copy(deep=True)

    result = pit_asof_join(decisions, source)

    assert result["row_id"].tolist() == [5, 3]
    pd.testing.assert_frame_equal(decisions, decisions_before)
    pd.testing.assert_frame_equal(source, source_before)


def test_pit_join_rejects_reference_date_as_availability() -> None:
    decisions = pd.DataFrame({"decision_timestamp": _utc(["2024-01-05T21:00:00Z"])})
    source = pd.DataFrame({"period_end": [date(2023, 12, 31)], "value": [1.0]})

    with pytest.raises(PITJoinError, match="not an availability timestamp"):
        pit_asof_join(decisions, source, available_time_col="period_end")


def test_pit_join_rejects_ambiguous_same_timestamp_records() -> None:
    decisions = pd.DataFrame({"decision_timestamp": _utc(["2024-01-05T21:00:00Z"])})
    source = pd.DataFrame(
        {
            "available_at_ts": _utc(["2024-01-03T13:30:00Z", "2024-01-03T13:30:00Z"]),
            "value": [1.0, 2.0],
        }
    )

    with pytest.raises(PITJoinError, match="ambiguous"):
        pit_asof_join(decisions, source)


def test_leakage_gate_detects_future_source_timestamp() -> None:
    frame = pd.DataFrame(
        {
            "available_at_ts": _utc(["2024-01-06T13:30:00Z"]),
            "decision_timestamp": _utc(["2024-01-05T21:00:00Z"]),
        }
    )

    with pytest.raises(PITLeakageError, match="PIT violation"):
        assert_no_pit_leakage(frame)


def test_date_only_availability_uses_end_of_new_york_day() -> None:
    timestamp = conservative_date_available_at("2024-03-10")

    assert timestamp.isoformat() == "2024-03-11T03:59:59.999999999+00:00"
