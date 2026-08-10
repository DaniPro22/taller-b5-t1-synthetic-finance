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


def compare_us_equity_calendars(start: DateLike, end: DateLike) -> dict[str, object]:
    """Compare XNYS and XNAS sessions/opens/closes over the requested interval."""

    start_ts, end_ts = _validated_bounds(start, end)
    nyse = xcals.get_calendar("XNYS")
    nasdaq = xcals.get_calendar("XNAS")
    nyse_sessions = nyse.sessions_in_range(start_ts, end_ts)
    nasdaq_sessions = nasdaq.sessions_in_range(start_ts, end_ts)
    nyse_schedule = nyse.schedule.loc[nyse_sessions, ["open", "close"]]
    nasdaq_schedule = nasdaq.schedule.loc[nasdaq_sessions, ["open", "close"]]
    joined = nyse_schedule.join(nasdaq_schedule, lsuffix="_xnys", rsuffix="_xnas", how="outer")
    return {
        "xnys_resolved_name": nyse.name,
        "xnas_resolved_name": nasdaq.name,
        "xnys_sessions": len(nyse_sessions),
        "xnas_sessions": len(nasdaq_sessions),
        "only_xnys": len(nyse_sessions.difference(nasdaq_sessions)),
        "only_xnas": len(nasdaq_sessions.difference(nyse_sessions)),
        "open_mismatches": int((joined["open_xnys"] != joined["open_xnas"]).sum()),
        "close_mismatches": int((joined["close_xnys"] != joined["close_xnas"]).sum()),
        "equivalent": nyse_schedule.equals(nasdaq_schedule),
    }


def build_us_equity_decision_calendar(
    start: DateLike,
    end: DateLike,
    *,
    decision_delay_seconds: int,
) -> pd.DataFrame:
    """Build the approved common US-equity calendar with decisions after close."""

    if decision_delay_seconds <= 0:
        raise CalendarError("decision timestamp must be strictly after the official close")
    comparison = compare_us_equity_calendars(start, end)
    if not comparison["equivalent"]:
        raise CalendarError("XNYS and XNAS calendars differ; a common calendar is unsafe")
    result = build_nyse_calendar(start, end)
    result["decision_timestamp"] = result["market_close"] + pd.to_timedelta(
        decision_delay_seconds, unit="s"
    )
    result["calendar"] = "US_EQUITY_XNYS_XNAS"
    return result
