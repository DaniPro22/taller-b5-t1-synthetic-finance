"""Pure, provider-independent forward market target calculations."""

from __future__ import annotations

import math
from collections.abc import Iterable
from itertools import pairwise

import pandas as pd


class MarketTargetError(ValueError):
    """Raised when market prices or the session calendar violate the contract."""


def total_return_log_returns(prices: Iterable[float]) -> tuple[float, ...]:
    """Return consecutive log returns from positive total-return prices."""

    values = tuple(float(value) for value in prices)
    if len(values) < 2:
        raise MarketTargetError("at least two total-return prices are required")
    if any(not math.isfinite(value) or value <= 0 for value in values):
        raise MarketTargetError("total-return prices must be finite and strictly positive")
    return tuple(math.log(current / previous) for previous, current in pairwise(values))


def annualized_realized_volatility(
    log_returns: Iterable[float],
    *,
    horizon_sessions: int = 20,
    annualization_sessions: int = 252,
) -> float:
    """Calculate sqrt((annualization / horizon) * sum(r**2))."""

    returns = tuple(float(value) for value in log_returns)
    if horizon_sessions <= 0 or annualization_sessions <= 0:
        raise MarketTargetError("horizon and annualization sessions must be positive")
    if len(returns) != horizon_sessions:
        raise MarketTargetError(
            f"expected exactly {horizon_sessions} log returns, got {len(returns)}"
        )
    if any(not math.isfinite(value) for value in returns):
        raise MarketTargetError("log returns must be finite")
    return math.sqrt((annualization_sessions / horizon_sessions) * sum(r**2 for r in returns))


def future_total_return(start_price: float, end_price: float) -> float:
    """Calculate the simple total return between decision t and t+horizon."""

    start = float(start_price)
    end = float(end_price)
    if any(not math.isfinite(value) or value <= 0 for value in (start, end)):
        raise MarketTargetError("total-return endpoints must be finite and strictly positive")
    return end / start - 1.0


def _validated_calendar(session_calendar: pd.DataFrame) -> pd.DataFrame:
    required = {"session_date", "market_close", "decision_timestamp", "split"}
    missing = sorted(required - set(session_calendar.columns))
    if missing:
        raise MarketTargetError(f"session calendar is missing columns: {missing}")

    calendar = session_calendar.loc[:, sorted(required)].copy()
    calendar["session_date"] = pd.to_datetime(calendar["session_date"], errors="raise").dt.date
    decisions = pd.to_datetime(calendar["decision_timestamp"], errors="raise", utc=True)
    closes = pd.to_datetime(calendar["market_close"], errors="raise", utc=True)
    if not (decisions > closes).all():
        raise MarketTargetError("every decision timestamp must be strictly after market close")
    if calendar["session_date"].duplicated().any():
        raise MarketTargetError("session calendar contains duplicate session dates")
    if not decisions.is_monotonic_increasing:
        calendar = calendar.assign(
            decision_timestamp=decisions,
            market_close=closes,
        ).sort_values("session_date")
    else:
        calendar["decision_timestamp"] = decisions
        calendar["market_close"] = closes
        calendar = calendar.sort_values("session_date")
    if calendar["session_date"].tolist() != sorted(calendar["session_date"].tolist()):
        raise MarketTargetError("session calendar cannot be ordered chronologically")
    return calendar.reset_index(drop=True)


def build_forward_targets(
    prices: pd.DataFrame,
    session_calendar: pd.DataFrame,
    *,
    horizon_sessions: int = 20,
    annualization_sessions: int = 252,
) -> pd.DataFrame:
    """Build leakage-auditable t+1..t+horizon labels on an official session grid.

    ``prices`` must contain one row per ``ticker`` and observed NYSE session with
    ``total_return_price``. Missing rows remain missing after the calendar join;
    they are never forward-filled or interpolated. ``session_calendar`` is the
    authority for session completeness, decision close timestamps and splits.
    """

    required = {"ticker", "session_date", "total_return_price"}
    missing = sorted(required - set(prices.columns))
    if missing:
        raise MarketTargetError(f"prices are missing columns: {missing}")
    if horizon_sessions <= 0:
        raise MarketTargetError("horizon_sessions must be positive")

    market = prices.loc[:, sorted(required)].copy()
    market["ticker"] = market["ticker"].astype("string")
    market["session_date"] = pd.to_datetime(market["session_date"], errors="raise").dt.date
    market["total_return_price"] = pd.to_numeric(market["total_return_price"], errors="coerce")
    if market[["ticker", "session_date"]].duplicated().any():
        raise MarketTargetError("prices contain duplicate ticker/session rows")

    calendar = _validated_calendar(session_calendar)
    calendar_dates = set(calendar["session_date"])
    outside = sorted(set(market["session_date"]) - calendar_dates)
    if outside:
        raise MarketTargetError(f"prices contain non-calendar sessions: {outside[:3]}")

    records: list[dict[str, object]] = []
    for ticker in market["ticker"].dropna().unique():
        ticker_prices = market.loc[
            market["ticker"] == ticker,
            [
                "session_date",
                "total_return_price",
            ],
        ]
        aligned = calendar.merge(ticker_prices, on="session_date", how="left", validate="1:1")
        for position, row in aligned.iterrows():
            record: dict[str, object] = {
                "ticker": str(ticker),
                "decision_date": row["session_date"],
                "decision_timestamp": row["decision_timestamp"],
                "split": row["split"],
                "horizon_sessions": horizon_sessions,
                "target_start_date": pd.NaT,
                "target_end_date": pd.NaT,
                "future_realized_volatility_20d": math.nan,
                "future_total_return_20d": math.nan,
                "target_is_valid": False,
                "target_invalid_reason": "",
                "max_target_market_timestamp": pd.NaT,
            }
            end_position = position + horizon_sessions
            if end_position >= len(aligned):
                record["target_invalid_reason"] = "incomplete_future_horizon"
                records.append(record)
                continue

            horizon = aligned.iloc[position : end_position + 1]
            record["target_start_date"] = horizon.iloc[1]["session_date"]
            record["target_end_date"] = horizon.iloc[-1]["session_date"]
            record["max_target_market_timestamp"] = horizon.iloc[-1]["market_close"]

            split = str(row["split"])
            if split not in {"train", "validation", "test"}:
                record["target_invalid_reason"] = "decision_outside_target_split"
            elif set(horizon["split"].astype(str)) != {split}:
                record["target_invalid_reason"] = "crosses_split_boundary"
            elif horizon["total_return_price"].isna().any():
                record["target_invalid_reason"] = "missing_price_in_horizon"
            else:
                values = horizon["total_return_price"].astype(float).tolist()
                try:
                    returns = total_return_log_returns(values)
                    record["future_realized_volatility_20d"] = annualized_realized_volatility(
                        returns,
                        horizon_sessions=horizon_sessions,
                        annualization_sessions=annualization_sessions,
                    )
                    record["future_total_return_20d"] = future_total_return(values[0], values[-1])
                except MarketTargetError:
                    record["target_invalid_reason"] = "invalid_total_return_price"
                else:
                    record["target_is_valid"] = True
            records.append(record)

    result = pd.DataFrame.from_records(records)
    if not result.empty:
        result["decision_timestamp"] = pd.to_datetime(result["decision_timestamp"], utc=True)
        result["max_target_market_timestamp"] = pd.to_datetime(
            result["max_target_market_timestamp"], utc=True
        )
    return result
