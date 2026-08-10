"""Shared pytest fixtures for the common-base phases."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from synthfinance.data.splits import ChronologicalSplitConfig
from synthfinance.models.contracts import CalendarId, GenerationMode, WindowBatch
from synthfinance.models.materialization import materialize_windows
from synthfinance.models.validation import contract_fixture


@pytest.fixture
def minimal_config(tmp_path: Path) -> Path:
    """Create a valid project config without external data dependencies."""

    config = tmp_path / "project.yaml"
    config.write_text(
        "\n".join(
            (
                "project_name: test-synthfinance",
                "contract_version: 0.1.0",
                "seed: 7",
                "timezone: America/New_York",
                "storage_timezone: UTC",
                "calendar_daily: calendar_day",
                "calendar_market: NYSE",
                "float_dtype: float32",
                "fail_on_pit_violation: true",
                "fail_on_schema_violation: true",
                "sec_scope: test_scope",
                "sec_pit_scope: test_pit_scope",
                "log_level: INFO",
                "json_logs: false",
                "paths: {}",
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return config


@pytest.fixture
def minimal_split_config(tmp_path: Path) -> Path:
    """Create compact chronological partitions for calendar and CLI tests."""

    config = tmp_path / "splits.yaml"
    config.write_text(
        "\n".join(
            (
                "train_start: 2024-01-01",
                "train_end: 2024-03-31",
                "validation_start: 2024-04-01",
                "validation_end: 2024-06-30",
                "test_start: 2024-07-01",
                "test_end: 2024-12-31",
                "embargo_sessions: 2",
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return config


@pytest.fixture
def compact_split_config() -> ChronologicalSplitConfig:
    """Return the shared compact split contract used by macro unit tests."""

    return ChronologicalSplitConfig(
        train_start=date(2024, 1, 1),
        train_end=date(2024, 3, 31),
        validation_start=date(2024, 4, 1),
        validation_end=date(2024, 6, 30),
        test_start=date(2024, 7, 1),
        test_end=date(2024, 12, 31),
        embargo_sessions=2,
    )


@pytest.fixture
def generator_batch() -> WindowBatch:
    """Materialize the small Phase 9 XNYS contract fixture."""

    panel, index, source_hash = contract_fixture()
    return materialize_windows(
        panel,
        index,
        source_manifest_hash=source_hash,
        calendar_id=CalendarId.CIVIL_DAILY,
        mode=GenerationMode.CAUSAL,
    )
