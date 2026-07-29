"""Artifact-level guards for the Macro MVP orchestration."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from synthfinance.data.macro_ingest import RawMacroBatch
from synthfinance.data.macro_pipeline import MacroBuildError, build_macro_mvp_artifacts
from synthfinance.data.registry import load_macro_registry
from synthfinance.data.splits import ChronologicalSplitConfig


def _splits() -> ChronologicalSplitConfig:
    return ChronologicalSplitConfig(
        train_start=date(2024, 1, 1),
        train_end=date(2024, 3, 31),
        validation_start=date(2024, 4, 1),
        validation_end=date(2024, 6, 30),
        test_start=date(2024, 7, 1),
        test_end=date(2024, 12, 31),
        embargo_sessions=2,
    )


def _batch(*, realtime_start: str = "2024-01-11") -> RawMacroBatch:
    return RawMacroBatch.create(
        series_id="initial_jobless_claims",
        source="fred_alfred",
        source_code="ICSA",
        source_dataset="offline_fixture",
        records=[
            {
                "date": "2024-01-06",
                "realtime_start": realtime_start,
                "realtime_end": "9999-12-31",
                "value": "202000",
            }
        ],
        request_metadata={"fixture": "unit"},
    )


def _other_enabled_failures() -> dict[str, str]:
    registry = load_macro_registry()
    return {
        entry.series_id: "absent from unit fixture"
        for entry in registry.enabled_entries
        if entry.series_id != "initial_jobless_claims"
    }


def test_build_requires_complete_enabled_status_partition(tmp_path: Path) -> None:
    with pytest.raises(MacroBuildError, match="disjoint partition"):
        build_macro_mvp_artifacts(
            registry=load_macro_registry(),
            split_config=_splits(),
            batches={"initial_jobless_claims": _batch()},
            failures={},
            output_dir=tmp_path / "macro",
            contract_version="0.1.0",
            project_config_hash="a" * 64,
        )

    assert not (tmp_path / "macro").exists()


def test_build_rejects_source_availability_after_test_horizon(tmp_path: Path) -> None:
    with pytest.raises(MacroBuildError, match="after test_end"):
        build_macro_mvp_artifacts(
            registry=load_macro_registry(),
            split_config=_splits(),
            batches={"initial_jobless_claims": _batch(realtime_start="2025-01-02")},
            failures=_other_enabled_failures(),
            output_dir=tmp_path / "macro",
            contract_version="0.1.0",
            project_config_hash="a" * 64,
        )

    assert not (tmp_path / "macro").exists()
