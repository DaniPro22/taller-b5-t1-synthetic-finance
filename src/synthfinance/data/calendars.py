"""Civil-day and NYSE session calendars with UTC market timestamps."""

from __future__ import annotations

from datetime import date
from typing import TypeAlias

import exchange_calendars as xcals
import pandas as pd

DateLike: TypeAlias = str | date | pd.Timestamp


class CalendarError(ValueError):
    """Raised when a requested calendar interval is invalid or unsupported."""


def _normalized_date(value: DateLike, *, name: str) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is not None:
        raise CalendarError(f"{name} must be a timezone-naive civil date")
    return timestamp.normalize()


def _validated_bounds(start: DateLike, end: DateLike) -> tuple[pd.Timestamp, pd.Timestamp]:
    start_ts = _normalized_date(start, name="start")
    end_ts = _normalized_date(end, name="end")
    if start_ts > end_ts:
        raise CalendarError("start must be on or before end")
    return start_ts, end_ts


def build_civil_calendar(start: DateLike, end: DateLike) -> pd.DataFrame:
    """Return every civil day, including weekends and holidays."""

    start_ts, end_ts = _validated_bounds(start, end)
    days = pd.date_range(start_ts, end_ts, freq="D")
    return pd.DataFrame(
        {
            "date": days.date,
            "calendar": "calendar_day",
            "is_weekend": days.dayofweek >= 5,
        }
    )


def build_nyse_calendar(start: DateLike, end: DateLike) -> pd.DataFrame:
    """Return official XNYS sessions and their open/close timestamps in UTC."""

    start_ts, end_ts = _validated_bounds(start, end)
    calendar = xcals.get_calendar("XNYS")
    try:
        sessions = calendar.sessions_in_range(start_ts, end_ts)
    except ValueError as exc:
        raise CalendarError(
            f"XNYS calendar cannot cover {start_ts.date()} to {end_ts.date()}"
        ) from exc

    schedule = calendar.schedule.loc[sessions]
    result = pd.DataFrame(
        {
            "session_date": sessions.date,
            "market_open": schedule["open"].to_numpy(),
            "market_close": schedule["close"].to_numpy(),
        }
    )
    result["market_open"] = pd.to_datetime(result["market_open"], utc=True)
    result["market_close"] = pd.to_datetime(result["market_close"], utc=True)
    result["decision_timestamp"] = result["market_close"]
    result["calendar"] = "NYSE"
    return result


def nyse_session_dates(start: DateLike, end: DateLike) -> tuple[date, ...]:
    """Return immutable session dates for split and embargo operations."""

    calendar = build_nyse_calendar(start, end)
    return tuple(calendar["session_date"].tolist())
