"""Pure target-contract tests; no live provider access is required."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from synthfinance.data.calendars import build_nyse_calendar
from synthfinance.data.market_pipeline import _market_copy_integrity
from synthfinance.data.market_targets import (
    MarketTargetError,
    annualized_realized_volatility,
    build_forward_targets,
    future_total_return,
    total_return_log_returns,
)


def _calendar(periods: int = 45) -> pd.DataFrame:
    sessions = pd.bdate_range("2024-01-02", periods=periods)
    split = ["train"] * periods
    closes = sessions.tz_localize("America/New_York") + pd.Timedelta(hours=16)
    return pd.DataFrame(
        {
            "session_date": sessions.date,
            "market_close": closes,
            "decision_timestamp": closes + pd.Timedelta(seconds=1),
            "split": split,
        }
    )


def _prices(calendar: pd.DataFrame, *, growth: float = 0.01) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ticker": "TEST",
            "session_date": calendar["session_date"],
            "total_return_price": [100.0 * math.exp(growth * i) for i in range(len(calendar))],
        }
    )


def test_exact_log_returns_rv20_and_future_return() -> None:
    prices = [100.0 * math.exp(0.01 * i) for i in range(21)]
    returns = total_return_log_returns(prices)

    assert returns == pytest.approx([0.01] * 20)
    assert annualized_realized_volatility(returns) == pytest.approx(math.sqrt(252) * 0.01)
    assert future_total_return(prices[0], prices[-1]) == pytest.approx(math.exp(0.2) - 1)


def test_adj_close_total_return_does_not_add_dividend_again() -> None:
    adjusted_prices = [100.0, 101.0]
    declared_dividend = 5.0
    returns = total_return_log_returns(adjusted_prices)
    assert returns == pytest.approx([math.log(1.01)])
    assert returns != pytest.approx([math.log((101.0 + declared_dividend) / 100.0)])


def test_targets_use_exactly_next_twenty_sessions_and_leave_last_twenty_invalid() -> None:
    calendar = _calendar()
    result = build_forward_targets(_prices(calendar), calendar)

    first = result.iloc[0]
    assert first["target_start_date"] == calendar.iloc[1]["session_date"]
    assert first["target_end_date"] == calendar.iloc[20]["session_date"]
    assert first["target_is_valid"]
    assert result.tail(20)["target_is_valid"].eq(False).all()
    assert set(result.tail(20)["target_invalid_reason"]) == {"incomplete_future_horizon"}


def test_target_is_invalid_when_horizon_crosses_a_split() -> None:
    calendar = _calendar()
    calendar.loc[20:, "split"] = "validation"
    result = build_forward_targets(_prices(calendar), calendar)

    assert not result.iloc[0]["target_is_valid"]
    assert result.iloc[0]["target_invalid_reason"] == "crosses_split_boundary"
    assert result.iloc[20]["target_is_valid"]


def test_missing_session_price_is_not_filled_or_interpolated() -> None:
    calendar = _calendar()
    prices = _prices(calendar).drop(index=10)
    result = build_forward_targets(prices, calendar)

    first = result.iloc[0]
    assert not first["target_is_valid"]
    assert first["target_invalid_reason"] == "missing_price_in_horizon"
    assert math.isnan(first["future_realized_volatility_20d"])
    assert math.isnan(first["future_total_return_20d"])


def test_target_lineage_makes_future_use_explicit_without_feature_leakage() -> None:
    calendar = _calendar()
    result = build_forward_targets(_prices(calendar), calendar)
    first = result.iloc[0]

    assert first["decision_timestamp"] < first["max_target_market_timestamp"]
    assert first["max_target_market_timestamp"] == calendar.iloc[20]["market_close"]


def test_decision_must_be_strictly_after_close() -> None:
    calendar = _calendar()
    calendar["decision_timestamp"] = calendar["market_close"]
    with pytest.raises(MarketTargetError, match="strictly after"):
        build_forward_targets(_prices(calendar), calendar)


def test_early_close_is_the_decision_timestamp() -> None:
    calendar = build_nyse_calendar("2024-07-01", "2024-07-05")
    july_third = calendar.loc[calendar["session_date"] == pd.Timestamp("2024-07-03").date()].iloc[0]

    assert july_third["decision_timestamp"] == pd.Timestamp("2024-07-03T17:00:00Z")
    assert july_third["decision_timestamp"] == july_third["market_close"]


def test_invalid_prices_and_duplicate_sessions_are_rejected() -> None:
    with pytest.raises(MarketTargetError, match="strictly positive"):
        total_return_log_returns([100.0, 0.0])

    calendar = _calendar()
    prices = pd.concat([_prices(calendar), _prices(calendar).iloc[[0]]], ignore_index=True)
    with pytest.raises(MarketTargetError, match="duplicate"):
        build_forward_targets(prices, calendar)


def test_native_market_integrity_detects_fabricated_rows_and_changed_values() -> None:
    source = pd.DataFrame(
        {
            "ticker": ["CVX", "CVX"],
            "date": pd.to_datetime(["2020-01-02", "2020-01-03"], utc=True),
            "adjClose": [100.0, 101.0],
        }
    )
    changed = source.copy()
    changed.loc[1, "adjClose"] = 100.5
    assert _market_copy_integrity([source], changed)["changed_numeric_values"] == 1
    fabricated = pd.concat(
        [source, source.tail(1).assign(date=pd.Timestamp("2020-01-04", tz="UTC"))]
    )
    assert _market_copy_integrity([source], fabricated)["key_or_row_mismatches"] == 1
