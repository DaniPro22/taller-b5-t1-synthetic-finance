"""Shared pytest fixtures for Phase 1."""

from __future__ import annotations

from pathlib import Path

import pytest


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
