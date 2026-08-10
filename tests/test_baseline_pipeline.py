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
    assert advanced["calendars"]["productive_artifact_status"]["civil_daily"] == (
        "available_from_phase_10"
    )
    assert reference_generator_ids() == ("baseline_simple",)
    assert get_reference_generator("baseline_simple").get_contract_version() == "2.0.1"


def test_baseline_config_freezes_daily_semantics_and_no_heavy_framework() -> None:
    config = yaml.safe_load(Path("configs/models/baseline.yaml").read_text(encoding="utf-8"))
    assert config["contract_version"] == "2.0.1"
    assert config["market_context"] == {
        "features": ["own_log_return", "spy_log_return", "sector_etf_log_return"],
        "alignment": "asof_backward_last_valid_feature_observation",
        "before_first_observation": "neutral_zero_and_unobserved",
        "after_first_observation": "last_known_valid_context_and_observed",
        "missing_observation": "preserve_last_valid_context_without_new_observation",
        "new_observation_flag": "valid_feature_observation_on_civil_date_only",
    }
    assert config["framework"] == "numpy"
    assert set(config["features"]["generated_semantics"]) == {
        "stock_endpoint",
        "reference_value",
        "flow_sum",
        "flow_average",
    }
    assert config["features"]["input_count"] == 28
    assert config["features"]["generated_count"] == 25
    assert config["fit"]["noise_multiplier_grid"] == [
        0.25,
        0.5,
        0.75,
        1.0,
        1.25,
        1.5,
        2.0,
        2.5,
        3.0,
        4.0,
    ]
    assert config["fit"]["grid_policy"] == "one_time_boundary_audit_expansion"
    assert config["fit"]["boundary_selection_policy"] == ("select_best_candidate_and_emit_warning")
    assert "log(predictive_variance)" in config["fit"]["nll_formula"]
    assert config["fit"]["residual_space"] == "model_ready_train_scaled"
    assert config["fit"]["predictive_scale"] == (
        "innovation_scale_daily*sqrt(horizon_calendar_days)*multiplier"
    )


def test_phase10_outputs_are_ignored() -> None:
    for path in (
        "data/processed/windows/civil_generative_window_index.parquet",
        "data/processed/models/baseline/baseline_manifest.json",
        "data/processed/panel/simple/panel_simple_causal",
    ):
        result = subprocess.run(["git", "check-ignore", "--quiet", path], check=False)
        assert result.returncode == 0
