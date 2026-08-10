"""Tests for strict canonical row and table contracts."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pandas as pd
import pytest
from pydantic import ValidationError

from synthfinance.data.schemas import (
    MacroDailyStatePIT,
    MacroObservationPIT,
    SyntheticDailySample,
)
from synthfinance.data.validation import TABLE_CONTRACTS, DataContractError, validate_table


def _macro_record(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "series_id": "ICSA",
        "source": "FRED",
        "source_dataset": "ALFRED",
        "geo": "US",
        "sector_scope": "macro",
        "native_frequency": "weekly",
        "variable_type": "count",
        "reference_start": date(2024, 1, 1),
        "reference_end": date(2024, 1, 7),
        "release_at_ts": datetime(2024, 1, 11, 13, 30, tzinfo=UTC),
        "available_at_ts": datetime(2024, 1, 11, 13, 31, tzinfo=UTC),
        "vintage_at_ts": None,
        "value": 202_000.0,
        "unit": "persons",
        "seasonal_adjustment": "SA",
        "is_revision": False,
        "revision_number": None,
        "availability_precision": "timestamp",
        "quality_flag": "ok",
        "source_url_or_id": "ICSA",
        "raw_hash": "abc123",
        "run_id": "run-1",
    }
    record.update(overrides)
    return record


def test_macro_contract_normalizes_aware_timestamp_to_utc() -> None:
    record = _macro_record(
        release_at_ts=datetime.fromisoformat("2024-01-11T08:30:00-05:00"),
        available_at_ts=datetime.fromisoformat("2024-01-11T08:31:00-05:00"),
    )

    observation = MacroObservationPIT.model_validate(record)

    assert observation.release_at_ts.tzinfo == UTC
    assert observation.release_at_ts.hour == 13


def test_macro_contract_rejects_naive_availability() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        MacroObservationPIT.model_validate(
            _macro_record(available_at_ts=datetime(2024, 1, 11, 8, 31))
        )


def test_macro_contract_rejects_availability_before_release() -> None:
    with pytest.raises(ValidationError, match="cannot precede"):
        MacroObservationPIT.model_validate(
            _macro_record(available_at_ts=datetime(2024, 1, 11, 13, 29, tzinfo=UTC))
        )


def test_daily_state_keeps_official_value_and_flag_consistent() -> None:
    with pytest.raises(ValidationError, match="official_value"):
        MacroDailyStatePIT(
            date=date(2024, 1, 11),
            series_id="ICSA",
            last_known_value=202_000.0,
            last_release_at_ts=datetime(2024, 1, 11, 13, 30, tzinfo=UTC),
            days_since_release=0,
            is_release_day=True,
            is_official_observation=False,
            official_value=202_000.0,
            observed_mask=1,
            native_frequency="weekly",
            variable_type="count",
            transform_id="log1p",
            split="test",
        )


def test_synthetic_contract_rejects_unordered_quantiles() -> None:
    with pytest.raises(ValidationError, match="q05 <= q50 <= q95"):
        SyntheticDailySample(
            run_id="run-1",
            model_id="baseline",
            model_version="0.1",
            seed=42,
            sample_id=0,
            series_id="ICSA",
            date=date(2024, 1, 12),
            synthetic_value_raw=2.0,
            synthetic_value_projected=2.0,
            q05=3.0,
            q50=2.0,
            q95=4.0,
            constraint_violation_raw=0.0,
            constraint_violation_final=0.0,
            conditioning_start=date(2024, 1, 1),
            conditioning_end=date(2024, 1, 11),
            max_available_at_used=datetime(2024, 1, 11, 13, 30, tzinfo=UTC),
            is_synthetic=True,
            lineage_json='{"source": "toy"}',
        )


def test_table_contract_accepts_extra_lineage_columns_but_rejects_duplicate_key() -> None:
    first = _macro_record()
    second = _macro_record(
        value=203_000.0,
        run_id="run-2",
    )
    frame = pd.DataFrame([first, second])
    frame["release_at_ts"] = pd.to_datetime(frame["release_at_ts"], utc=True)
    frame["available_at_ts"] = pd.to_datetime(frame["available_at_ts"], utc=True)
    frame["extra_source_column"] = "preserved"

    with pytest.raises(DataContractError, match="duplicate"):
        validate_table(frame, "macro_observations_pit")


def test_table_contract_accepts_one_valid_record() -> None:
    frame = pd.DataFrame([_macro_record()])
    frame["release_at_ts"] = pd.to_datetime(frame["release_at_ts"], utc=True)
    frame["available_at_ts"] = pd.to_datetime(frame["available_at_ts"], utc=True)

    validate_table(frame, "macro_observations_pit")


def test_table_contract_rejects_noncanonical_numeric_dtype() -> None:
    frame = pd.DataFrame([_macro_record(value=202_000)])
    frame["release_at_ts"] = pd.to_datetime(frame["release_at_ts"], utc=True)
    frame["available_at_ts"] = pd.to_datetime(frame["available_at_ts"], utc=True)

    with pytest.raises(DataContractError, match="value must have canonical dtype float64"):
        validate_table(frame, "macro_observations_pit")


def test_fundamental_logical_key_preserves_two_periods_in_same_filing() -> None:
    assert TABLE_CONTRACTS["fundamental_observations_pit"].logical_key == (
        "ticker",
        "cik",
        "feature_id",
        "period_end",
        "available_at_ts",
        "accession_number",
    )
    common = {
        "ticker": "CVX",
        "cik": "0000093410",
        "sector": "Energy",
        "feature_id": "revenue",
        "variable_type": "flow_sum",
        "period_start": date(2023, 1, 1),
        "available_at_ts": datetime(2024, 2, 20, 21, 0, tzinfo=UTC),
        "accession_number": "0000093410-24-000001",
        "form": "10-K",
        "value": 1.0,
        "unit": "USD",
        "is_reliable": True,
        "is_restatement": False,
        "availability_precision": "timestamp",
        "source_table": "fixture",
        "lineage_json": "{}",
    }
    frame = pd.DataFrame(
        [
            {**common, "period_end": date(2023, 9, 30)},
            {**common, "period_end": date(2023, 12, 31)},
        ]
    )
    frame["available_at_ts"] = pd.to_datetime(frame["available_at_ts"], utc=True)
    validate_table(frame, "fundamental_observations_pit")
