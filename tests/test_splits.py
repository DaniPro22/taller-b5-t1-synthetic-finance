"""Tests for frozen chronological splits and session embargoes."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

from synthfinance.data.calendars import nyse_session_dates
from synthfinance.data.splits import (
    ChronologicalSplitConfig,
    SplitConfigError,
    assert_split_order,
    assign_splits,
    embargo_session_dates,
    load_split_config,
)


def test_default_split_config_matches_approved_dates() -> None:
    config = load_split_config()

    assert config.train_start == date(2009, 5, 7)
    assert config.train_end == date(2018, 12, 31)
    assert config.validation_start == date(2019, 1, 1)
    assert config.validation_end == date(2021, 12, 31)
    assert config.test_start == date(2022, 1, 1)
    assert config.test_end == date(2026, 1, 23)
    assert config.embargo_sessions == 20


def test_embargo_marks_first_n_sessions_of_validation_and_test(
    minimal_split_config: Path,
) -> None:
    config = load_split_config(minimal_split_config)
    sessions = nyse_session_dates(config.train_start, config.test_end)
    embargoed = embargo_session_dates(sessions, config)

    validation_embargo = sorted(
        day for day in embargoed if config.validation_start <= day <= config.validation_end
    )
    test_embargo = sorted(day for day in embargoed if config.test_start <= day <= config.test_end)
    assert validation_embargo == [date(2024, 4, 1), date(2024, 4, 2)]
    assert test_embargo == [date(2024, 7, 1), date(2024, 7, 2)]


def test_assign_splits_is_chronological_and_preserves_input(
    minimal_split_config: Path,
) -> None:
    config = load_split_config(minimal_split_config)
    sessions = nyse_session_dates(config.train_start, config.test_end)
    frame = pd.DataFrame(
        {
            "date": [
                date(2024, 3, 29),
                date(2024, 4, 1),
                date(2024, 4, 3),
                date(2024, 7, 1),
                date(2024, 7, 3),
            ]
        }
    )
    original = frame.copy()

    assigned = assign_splits(
        frame,
        date_col="date",
        config=config,
        market_sessions=sessions,
    )

    assert assigned["split"].tolist() == [
        "train",
        "embargo",
        "validation",
        "embargo",
        "test",
    ]
    assert_split_order(assigned, date_col="date")
    pd.testing.assert_frame_equal(frame, original)


def test_split_config_rejects_overlap_or_reversed_boundaries() -> None:
    with pytest.raises(ValidationError, match="split dates must satisfy"):
        ChronologicalSplitConfig(
            train_start=date(2020, 1, 1),
            train_end=date(2020, 12, 31),
            validation_start=date(2020, 6, 1),
            validation_end=date(2021, 12, 31),
            test_start=date(2022, 1, 1),
            test_end=date(2023, 1, 1),
            embargo_sessions=20,
        )


def test_embargo_rejects_partition_with_too_few_sessions() -> None:
    config = ChronologicalSplitConfig(
        train_start=date(2024, 1, 1),
        train_end=date(2024, 1, 2),
        validation_start=date(2024, 1, 3),
        validation_end=date(2024, 1, 4),
        test_start=date(2024, 1, 5),
        test_end=date(2024, 1, 6),
        embargo_sessions=3,
    )

    with pytest.raises(SplitConfigError, match="cannot apply"):
        embargo_session_dates(
            [date(2024, 1, 3), date(2024, 1, 4), date(2024, 1, 5)],
            config,
        )
