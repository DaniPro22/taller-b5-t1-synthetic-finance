"""Calendar tests for civil days, NYSE holidays and daylight saving time."""

from __future__ import annotations

from datetime import date

import pandas as pd

from synthfinance.data.calendars import (
    CalendarError,
    build_civil_calendar,
    build_nyse_calendar,
    build_us_equity_decision_calendar,
    compare_us_equity_calendars,
)


def test_civil_calendar_includes_weekend_and_holiday() -> None:
    calendar = build_civil_calendar("2024-07-04", "2024-07-07")

    assert calendar["date"].tolist() == [
        date(2024, 7, 4),
        date(2024, 7, 5),
        date(2024, 7, 6),
        date(2024, 7, 7),
    ]
    assert calendar["is_weekend"].tolist() == [False, False, True, True]


def test_nyse_calendar_excludes_independence_day_and_tracks_early_close() -> None:
    calendar = build_nyse_calendar("2024-07-01", "2024-07-05")

    assert date(2024, 7, 4) not in set(calendar["session_date"])
    july_third = calendar.loc[calendar["session_date"] == date(2024, 7, 3)].iloc[0]
    assert july_third["market_close"].isoformat() == "2024-07-03T17:00:00+00:00"
    assert july_third["decision_timestamp"] == july_third["market_close"]


def test_nyse_open_utc_hour_changes_with_new_york_dst() -> None:
    calendar = build_nyse_calendar("2024-03-08", "2024-03-11")
    opens = dict(zip(calendar["session_date"], calendar["market_open"], strict=True))

    assert opens[date(2024, 3, 8)].hour == 14
    assert opens[date(2024, 3, 11)].hour == 13


def test_calendar_rejects_reversed_bounds() -> None:
    try:
        build_civil_calendar("2024-02-01", "2024-01-01")
    except CalendarError as exc:
        assert "start must be" in str(exc)
    else:
        raise AssertionError("reversed calendar bounds were accepted")


def test_xnys_xnas_are_equivalent_for_frozen_market_period() -> None:
    audit = compare_us_equity_calendars("2010-01-01", "2026-01-23")
    assert audit["equivalent"] is True
    assert audit["xnys_sessions"] == audit["xnas_sessions"] == 4039
    assert audit["only_xnys"] == audit["only_xnas"] == 0
    assert audit["open_mismatches"] == audit["close_mismatches"] == 0


def test_common_us_equity_decision_is_after_early_close() -> None:
    calendar = build_us_equity_decision_calendar(
        "2024-07-03", "2024-07-03", decision_delay_seconds=1
    )
    row = calendar.iloc[0]
    assert row["market_close"] == pd.Timestamp("2024-07-03T17:00:00Z")
    assert row["decision_timestamp"] == pd.Timestamp("2024-07-03T17:00:01Z")
