"""Scientific contract tests for Macro MVP PIT normalization and daily state."""

from __future__ import annotations

from datetime import date

import pandas as pd

from synthfinance.data.macro_ingest import RawMacroBatch
from synthfinance.data.macro_normalize import (
    build_macro_daily_state,
    normalize_alfred_batch,
)
from synthfinance.data.registry import load_macro_registry
from synthfinance.data.splits import ChronologicalSplitConfig
from synthfinance.data.validation import validate_table


def _split_config() -> ChronologicalSplitConfig:
    return ChronologicalSplitConfig(
        train_start=date(2024, 1, 1),
        train_end=date(2024, 3, 31),
        validation_start=date(2024, 4, 1),
        validation_end=date(2024, 6, 30),
        test_start=date(2024, 7, 1),
        test_end=date(2024, 12, 31),
        embargo_sessions=2,
    )


def _raw_batch() -> RawMacroBatch:
    return RawMacroBatch.create(
        series_id="initial_jobless_claims",
        source="fred_alfred",
        source_code="ICSA",
        source_dataset="offline_fixture",
        records=[
            {
                "date": "2024-01-06",
                "realtime_start": "2024-01-11",
                "realtime_end": "2024-01-17",
                "value": "200000",
            },
            {
                "date": "2024-01-06",
                "realtime_start": "2024-01-18",
                "realtime_end": "9999-12-31",
                "value": "205000",
            },
            {
                "date": "2024-01-13",
                "realtime_start": "2024-01-18",
                "realtime_end": "9999-12-31",
                "value": "210000",
            },
            {
                "date": "2024-01-20",
                "realtime_start": "2024-01-25",
                "realtime_end": "9999-12-31",
                "value": ".",
            },
        ],
        request_metadata={"fixture": "unit"},
    )


def test_alfred_normalization_preserves_revisions_and_missing_count() -> None:
    registry = load_macro_registry()
    spec = registry.by_id()["initial_jobless_claims"]

    frame, report = normalize_alfred_batch(_raw_batch(), spec, run_id="test-run")

    validate_table(frame, "macro_observations_pit")
    assert len(frame) == 3
    assert report.missing_value_records == 1
    assert report.revisions == 1
    assert frame["revision_number"].tolist() == [0, 1, 0]
    assert frame["is_revision"].tolist() == [False, True, False]
    assert frame["reference_start"].iloc[0] == date(2023, 12, 31)
    assert frame["reference_end"].iloc[0] == date(2024, 1, 6)
    assert str(frame["available_at_ts"].dtype) == "datetime64[ns, UTC]"
    assert frame["availability_precision"].eq("date_only").all()
    assert frame["observation_date"].tolist() == [
        date(2024, 1, 6),
        date(2024, 1, 6),
        date(2024, 1, 13),
    ]
    assert frame["vintage_date"].tolist() == [
        date(2024, 1, 11),
        date(2024, 1, 18),
        date(2024, 1, 18),
    ]
    assert frame["is_initial_release"].tolist() == [True, False, True]
    assert pd.isna(frame["previous_value"].iloc[0])
    assert frame["previous_value"].iloc[1] == 200000.0
    assert frame["request_lineage_json"].str.contains("raw_hash").all()


def test_daily_state_uses_only_last_legally_available_release() -> None:
    registry = load_macro_registry()
    spec = registry.by_id()["initial_jobless_claims"]
    observations, _ = normalize_alfred_batch(_raw_batch(), spec, run_id="test-run")

    state = build_macro_daily_state(
        observations,
        registry,
        split_config=_split_config(),
    )

    validate_table(state, "macro_daily_state_pit")
    before_release = state.loc[state["date"] == date(2024, 1, 10)].iloc[0]
    first_release = state.loc[state["date"] == date(2024, 1, 11)].iloc[0]
    between = state.loc[state["date"] == date(2024, 1, 12)].iloc[0]
    next_release = state.loc[state["date"] == date(2024, 1, 18)].iloc[0]

    assert pd.isna(before_release["last_known_value"])
    assert first_release["last_known_value"] == 200000.0
    assert first_release["official_value"] == 200000.0
    assert first_release["observed_mask"] == 1
    assert between["last_known_value"] == 200000.0
    assert pd.isna(between["official_value"])
    assert between["days_since_release"] == 1
    assert next_release["last_known_value"] == 210000.0
    assert next_release["last_release_at_ts"] <= pd.Timestamp("2024-01-19T04:59:59.999999999Z")
    assert set(state["split"]) == {"train", "validation", "test"}
