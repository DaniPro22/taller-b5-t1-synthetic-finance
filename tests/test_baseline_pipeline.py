from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

from synthfinance.models.reference_registry import (
    get_reference_generator,
    reference_generator_ids,
)


def test_reference_registry_is_separate_from_four_advanced_slots() -> None:
    advanced = yaml.safe_load(
        Path("configs/models/common_contract.yaml").read_text(encoding="utf-8")
    )
    assert [item["generator_id"] for item in advanced["generators"]] == [
        "generator_a",
        "generator_b",
        "generator_c",
        "generator_d",
    ]
    assert reference_generator_ids() == ("baseline_simple",)
    assert get_reference_generator("baseline_simple").get_contract_version() == "2.0.0"


def test_baseline_config_freezes_daily_semantics_and_no_heavy_framework() -> None:
    config = yaml.safe_load(Path("configs/models/baseline.yaml").read_text(encoding="utf-8"))
    assert config["contract_version"] == "2.0.0"
    assert config["framework"] == "numpy"
    assert set(config["features"]["generated_semantics"]) == {
        "stock_endpoint",
        "reference_value",
        "flow_sum",
        "flow_average",
    }
    assert config["features"]["input_count"] == 28
    assert config["features"]["generated_count"] == 25


def test_phase10_outputs_are_ignored() -> None:
    for path in (
        "data/processed/windows/civil_generative_window_index.parquet",
        "data/processed/models/baseline/baseline_manifest.json",
        "data/processed/panel/simple/panel_simple_causal",
    ):
        result = subprocess.run(["git", "check-ignore", "--quiet", path], check=False)
        assert result.returncode == 0
