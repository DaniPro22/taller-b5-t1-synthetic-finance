"""Frozen benchmark registry, manifest and Git-safety tests."""

from __future__ import annotations

from pathlib import Path

from synthfinance.data.benchmark_pipeline import _git_ignores, load_benchmark_config
from synthfinance.data.transformations import canonical_hash


def test_frozen_benchmark_registry_has_exact_series_and_seed() -> None:
    config = load_benchmark_config(Path("configs/benchmark/masked_daily.yaml"))

    assert config["seed"] == 20260731
    assert len(config["series"]) == 15
    assert config["series"] == [
        "CVX",
        "DVN",
        "OXY",
        "CTRA",
        "OKE",
        "HAL",
        "CNP",
        "D",
        "PEG",
        "AEE",
        "EIX",
        "AEP",
        "XLE",
        "XLU",
        "SPY",
    ]
    assert config["test_policy"]["frozen"] is True
    assert config["test_policy"]["regenerate_during_tuning"] is False


def test_hash_is_reproducible_and_complete_outputs_are_ignored() -> None:
    payload = {"scheme": "pseudo_weekly", "dates": ["2022-01-07"], "seed": 20260731}

    assert canonical_hash(payload) == canonical_hash(payload)
    for path in (
        Path("data/processed/benchmark/masked_daily_benchmark.parquet"),
        Path("data/processed/benchmark/benchmark_test_manifest.json"),
        Path("data/processed/transforms/panel_transformed.parquet"),
        Path("data/processed/windows/generative_window_index.parquet"),
    ):
        assert _git_ignores(path)
