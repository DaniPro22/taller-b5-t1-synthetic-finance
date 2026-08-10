"""Leakage-safe point-in-time temporal operations."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from zoneinfo import ZoneInfo

import pandas as pd

FORBIDDEN_AVAILABILITY_COLUMNS = frozenset(
    {"date", "period_end", "reference_date", "reference_end"}
)


class PITJoinError(ValueError):
    """Raised when a temporal join cannot prove point-in-time safety."""


class PITLeakageError(PITJoinError):
    """Raised when source availability exceeds a decision timestamp."""


def conservative_date_available_at(
    release_date: date | str,
    *,
    local_timezone: str = "America/New_York",
) -> pd.Timestamp:
    """Map a date-only release to the last nanosecond of that local day in UTC."""

    day = pd.Timestamp(release_date)
    if day.tzinfo is not None:
        raise PITJoinError("release_date must be timezone-naive when precision is date_only")
    next_midnight = (day.normalize() + pd.Timedelta(days=1)).tz_localize(
        ZoneInfo(local_timezone),
        ambiguous="raise",
        nonexistent="raise",
    )
    return (next_midnight - pd.Timedelta(nanoseconds=1)).tz_convert("UTC")


def _require_utc_column(frame: pd.DataFrame, column: str, *, allow_null: bool = False) -> None:
    if column not in frame.columns:
        raise PITJoinError(f"missing timestamp column: {column}")
    if not isinstance(frame[column].dtype, pd.DatetimeTZDtype):
        raise PITJoinError(f"{column} must have dtype datetime64[ns, UTC]")
    if str(frame[column].dt.tz) != "UTC":
        raise PITJoinError(f"{column} must use UTC timezone")
    if not allow_null and frame[column].isna().any():
        raise PITJoinError(f"{column} cannot contain null timestamps")


def assert_no_pit_leakage(
    frame: pd.DataFrame,
    *,
    available_time_col: str = "available_at_ts",
    decision_time_col: str = "decision_timestamp",
) -> None:
    """Prove that every matched source value was available at decision time."""

    _require_utc_column(frame, available_time_col, allow_null=True)
    _require_utc_column(frame, decision_time_col)
    matched = frame[available_time_col].notna()
    violations = matched & (frame[available_time_col] > frame[decision_time_col])
    if violations.any():
        sample = frame.loc[
            violations,
            [available_time_col, decision_time_col],
        ].head(3)
        raise PITLeakageError(
            f"{int(violations.sum())} PIT violation(s): available_at_ts exceeds decision time; "
            f"examples={sample.to_dict(orient='records')}"
        )


def pit_asof_join(
    decisions: pd.DataFrame,
    source: pd.DataFrame,
    *,
    decision_time_col: str = "decision_timestamp",
    available_time_col: str = "available_at_ts",
    by: str | Sequence[str] | None = None,
    allow_exact_matches: bool = True,
) -> pd.DataFrame:
    """Backward as-of join that preserves decision order and rejects leakage."""

    if available_time_col in FORBIDDEN_AVAILABILITY_COLUMNS:
        raise PITJoinError(
            f"{available_time_col!r} is an economic/reference date, not an availability timestamp"
        )
    if decision_time_col == available_time_col:
        raise PITJoinError("decision and availability columns must be distinct")
    if available_time_col in decisions.columns:
        raise PITJoinError(
            f"left table already contains {available_time_col}; "
            "matched availability would be ambiguous"
        )

    by_columns = [by] if isinstance(by, str) else list(by or ())
    for column in by_columns:
        if column not in decisions.columns or column not in source.columns:
            raise PITJoinError(f"join key must exist in both tables: {column}")

    _require_utc_column(decisions, decision_time_col)
    _require_utc_column(source, available_time_col)

    duplicate_keys = [*by_columns, available_time_col]
    duplicates = source.duplicated(duplicate_keys, keep=False)
    if duplicates.any():
        raise PITJoinError(
            "source availability keys are ambiguous; duplicate "
            f"{duplicate_keys}: {int(duplicates.sum())} rows"
        )

    order_column = "__pit_original_order__"
    if order_column in decisions.columns or order_column in source.columns:
        raise PITJoinError(f"reserved internal column already exists: {order_column}")

    left = decisions.copy()
    right = source.copy()
    left[order_column] = range(len(left))
    left_sort = [decision_time_col, *by_columns]
    right_sort = [available_time_col, *by_columns]
    left = left.sort_values(left_sort, kind="stable")
    right = right.sort_values(right_sort, kind="stable")

    merged = pd.merge_asof(
        left,
        right,
        left_on=decision_time_col,
        right_on=available_time_col,
        by=by_columns or None,
        direction="backward",
        allow_exact_matches=allow_exact_matches,
        suffixes=("", "_source"),
    )
    assert_no_pit_leakage(
        merged,
        available_time_col=available_time_col,
        decision_time_col=decision_time_col,
    )
    return (
        merged.sort_values(order_column, kind="stable")
        .drop(columns=order_column)
        .reset_index(drop=True)
    )
