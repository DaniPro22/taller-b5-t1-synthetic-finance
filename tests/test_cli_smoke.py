"""Smoke tests for commands implemented through Phase 11."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml
from typer.testing import CliRunner

from synthfinance.cli import app
from synthfinance.data.registry import SourceKind, load_macro_registry

runner = CliRunner()


def test_validate_config_json(minimal_config: Path) -> None:
    result = runner.invoke(
        app,
        ["validate-config", "--config", str(minimal_config), "--seed", "11", "--json-output"],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["status"] == "valid"
    assert payload["settings"]["seed"] == 11
    assert len(payload["config_hash"]) == 64


def test_doctor_is_read_only(minimal_config: Path, tmp_path: Path) -> None:
    before = sorted(path.relative_to(tmp_path) for path in tmp_path.rglob("*"))
    result = runner.invoke(
        app,
        ["doctor", "--config", str(minimal_config), "--json-output"],
    )
    after = sorted(path.relative_to(tmp_path) for path in tmp_path.rglob("*"))

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["errors"] == 0
    assert payload["status"] in {"pass", "warn"}
    assert before == after


def test_doctor_strict_paths_rejects_configured_missing_path(
    minimal_config: Path,
    tmp_path: Path,
) -> None:
    result = runner.invoke(
        app,
        ["doctor", "--config", str(minimal_config), "--strict-paths", "--json-output"],
        env={"SEC_FUNDAMENTALS_ROOT": str(tmp_path / "missing")},
    )

    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["errors"] == 1
    assert payload["status"] == "fail"


def test_build_calendars_dry_run_is_read_only(
    minimal_config: Path,
    minimal_split_config: Path,
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "calendars"
    result = runner.invoke(
        app,
        [
            "build-calendars",
            "--config",
            str(minimal_config),
            "--split-config",
            str(minimal_split_config),
            "--output-dir",
            str(output_dir),
            "--dry-run",
            "--json-output",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["status"] == "validated"
    assert payload["calendar_daily"]["rows"] == 366
    assert payload["calendar_market"]["id"] == "NYSE"
    assert not output_dir.exists()


def test_build_calendars_writes_manifest_and_two_calendars(
    minimal_config: Path,
    minimal_split_config: Path,
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "calendars"
    result = runner.invoke(
        app,
        [
            "build-calendars",
            "--config",
            str(minimal_config),
            "--split-config",
            str(minimal_split_config),
            "--output-dir",
            str(output_dir),
            "--json-output",
        ],
    )

    assert result.exit_code == 0, result.output
    assert (output_dir / "calendar_daily.csv").is_file()
    assert (output_dir / "calendar_nyse.csv").is_file()
    manifest = json.loads((output_dir / "calendar_manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "built"
    assert len(manifest["files"]["calendar_daily"]["sha256"]) == 64


def test_build_calendars_honors_configured_project_data_root(
    minimal_config: Path,
    minimal_split_config: Path,
    tmp_path: Path,
) -> None:
    data_root = tmp_path / "external-data"
    result = runner.invoke(
        app,
        [
            "build-calendars",
            "--config",
            str(minimal_config),
            "--split-config",
            str(minimal_split_config),
            "--json-output",
        ],
        env={"PROJECT_DATA_ROOT": str(data_root)},
    )

    assert result.exit_code == 0, result.output
    output_dir = data_root / "processed" / "calendars"
    assert (output_dir / "calendar_daily.csv").is_file()
    assert (output_dir / "calendar_nyse.csv").is_file()
    manifest = json.loads((output_dir / "calendar_manifest.json").read_text(encoding="utf-8"))
    assert manifest["files"]["calendar_daily"]["path"] == "calendar_daily.csv"


def _write_macro_fixture(path: Path) -> None:
    series: dict[str, object] = {}
    for spec in load_macro_registry().entries:
        if spec.native_frequency.value == "weekly":
            period = "2020-01-03"
        elif spec.native_frequency.value == "monthly":
            period = "2020-01"
        else:
            period = "2020-01-01"
        period_field = "period" if spec.source is SourceKind.EIA else "date"
        value_field = spec.source_data_field if spec.source is SourceKind.EIA else "value"
        series[spec.series_id] = {
            "source_dataset": "offline_fixture",
            "records": [{period_field: period, value_field: "100"}],
        }
    path.write_text(
        json.dumps({"series": series}),
        encoding="utf-8",
    )


def test_build_macro_mvp_dry_run_is_read_only(
    minimal_config: Path,
    minimal_split_config: Path,
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "macro"
    result = runner.invoke(
        app,
        [
            "build-macro-mvp",
            "--config",
            str(minimal_config),
            "--split-config",
            str(minimal_split_config),
            "--output-dir",
            str(output_dir),
            "--dry-run",
            "--json-output",
        ],
        env={"FRED_API_KEY": ""},
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["status"] == "validated"
    assert payload["series"]["frozen_total"] == 15
    assert payload["series"]["enabled"] == 15
    assert payload["series"]["blocked"] == 0
    assert not output_dir.exists()


def test_build_macro_mvp_from_complete_fixture_writes_only_native_artifacts(
    minimal_config: Path,
    minimal_split_config: Path,
    tmp_path: Path,
) -> None:
    fixture = tmp_path / "macro-fixture.json"
    output_dir = tmp_path / "macro"
    _write_macro_fixture(fixture)

    result = runner.invoke(
        app,
        [
            "build-macro-mvp",
            "--config",
            str(minimal_config),
            "--split-config",
            str(minimal_split_config),
            "--fixture",
            str(fixture),
            "--output-dir",
            str(output_dir),
            "--json-output",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["status"] == "CERTIFIED"
    assert payload["series"] == {
        "total": 15,
        "global": 5,
        "Energy": 5,
        "Utilities": 5,
        "fetch_failed": 0,
    }
    expected_files = {
        "macro_global_native.parquet",
        "macro_energy_native.parquet",
        "macro_utilities_native.parquet",
        "macro_native_quality.json",
        "macro_native_manifest.json",
    }
    assert {item.name for item in output_dir.iterdir()} == expected_files
    manifest = json.loads((output_dir / "macro_native_manifest.json").read_text(encoding="utf-8"))
    quality = json.loads((output_dir / "macro_native_quality.json").read_text(encoding="utf-8"))
    assert all(Path(item["path"]).name == item["path"] for item in manifest["files"].values())
    assert quality["invariants"]["daily_rows"] == 0
    assert quality["invariants"]["interpolation"] is False
    assert quality["invariants"]["groups_are_separate"] is True
    for filename in (
        "macro_global_native.parquet",
        "macro_energy_native.parquet",
        "macro_utilities_native.parquet",
    ):
        frame = pd.read_parquet(output_dir / filename)
        assert frame["series_id"].nunique() == 5
        assert "daily" not in set(frame["native_frequency"])
        assert not frame["is_interpolated"].any()
        assert frame["reference_end"].min().isoformat() >= "2010-01-01"
        assert frame["reference_end"].max().isoformat() <= "2026-01-23"


def test_build_macro_mvp_rejects_incomplete_fixture_without_opt_in(
    minimal_config: Path,
    minimal_split_config: Path,
    tmp_path: Path,
) -> None:
    fixture = tmp_path / "macro-fixture.json"
    output_dir = tmp_path / "macro"
    _write_macro_fixture(fixture)
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    del payload["series"]["initial_jobless_claims"]
    fixture.write_text(json.dumps(payload), encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "build-macro-mvp",
            "--config",
            str(minimal_config),
            "--split-config",
            str(minimal_split_config),
            "--fixture",
            str(fixture),
            "--output-dir",
            str(output_dir),
            "--json-output",
        ],
    )

    assert result.exit_code == 2
    assert "fixture omits enabled" in result.output
    assert not output_dir.exists()


def test_help_lists_commands_through_phase_11() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "doctor" in result.output
    assert "validate-config" in result.output
    assert "build-calendars" in result.output
    assert "build-macro-mvp" in result.output
    assert "build-fundamentals-pilot" in result.output
    assert "build-market-targets" in result.output
    assert "build-original-panel" in result.output
    assert "build-common-windows" in result.output
    assert "build-masked-benchmark" in result.output
    assert "validate-constraints" in result.output
    assert "validate-generator-contract" in result.output
    assert "build-simple-baseline" in result.output
    assert "build-downstream-dataset" in result.output
    assert "select-downstream-models" in result.output
    assert "validate-downstream-contract" in result.output
    assert "audit-downstream-utility" in result.output
    assert "train-generator" not in result.output


def test_validate_generator_contract_uses_fixtures_only() -> None:
    result = runner.invoke(app, ["validate-generator-contract", "--json-output"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["status"] == "CERTIFIED"
    assert payload["contract_version"] == "2.0.1"
    assert payload["batch_shape"] == [2, 3, 28]
    assert payload["generated_shape"] == [2, 2, 3, 25]
    assert payload["input_feature_schema_hash"] != payload["generated_feature_schema_hash"]


def test_validate_downstream_contract_fixture_safe_is_explicit_and_offline(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    for name in ("FRED_API_KEY", "EIA_API_KEY", "TIINGO_API_KEY"):
        monkeypatch.delenv(name, raising=False)

    def fail_real_mode(*args: object, **kwargs: object) -> None:
        raise AssertionError("fixture-safe mode called the real dataset validator")

    monkeypatch.setattr("synthfinance.cli.validate_downstream_contract", fail_real_mode)
    before = tuple(tmp_path.rglob("*"))
    result = runner.invoke(app, ["validate-downstream-contract", "--fixture-safe"])
    after = tuple(tmp_path.rglob("*"))

    assert result.exit_code == 0, result.output
    payload = yaml.safe_load(result.output)
    assert payload["status"] == "FIXTURE_CONTRACT_CERTIFIED"
    assert payload["status"] != "DATASET_CERTIFIED"
    assert payload["validation_mode"] == "fixture_safe"
    assert payload["test_status"] == "sealed_not_evaluated"
    assert payload["input_channels"] == 28
    assert payload["generated_channels"] == 25
    assert before == after


def test_validate_downstream_contract_default_never_falls_back_to_fixtures(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    fixture_calls = 0

    def count_fixture_calls(*args: object, **kwargs: object) -> dict[str, object]:
        nonlocal fixture_calls
        fixture_calls += 1
        return {"status": "FIXTURE_CONTRACT_CERTIFIED"}

    monkeypatch.setattr(
        "synthfinance.cli.validate_downstream_fixture_contract", count_fixture_calls
    )
    source = Path(__file__).resolve().parents[1] / "configs/downstream/common.yaml"
    config = yaml.safe_load(source.read_text(encoding="utf-8"))
    config["inputs"]["panel"] = "data/processed/clean-room-missing/panel.parquet"
    config["inputs"]["window_index"] = "data/processed/clean-room-missing/windows.parquet"
    config["inputs"]["transform_state"] = "data/processed/clean-room-missing/state.json"
    missing_config = tmp_path / "downstream-missing.yaml"
    missing_config.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")

    result = runner.invoke(
        app,
        ["validate-downstream-contract", "--config", str(missing_config)],
    )

    assert result.exit_code == 2
    assert "No such file or directory" in result.output
    assert "clean-room-missing" in result.output
    assert "FIXTURE_CONTRACT_CERTIFIED" not in result.output
    assert fixture_calls == 0


def test_validate_downstream_contract_default_reports_real_dataset_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_real_validation(*args: object, **kwargs: object) -> dict[str, object]:
        return {
            "quality": {
                "status": "DATASET_CERTIFIED",
                "semantic_schema_hash": "fixture-real-hash",
                "test_status": "sealed_not_evaluated",
            },
            "synthetic_smoke": {"status": "PASSED"},
        }

    def fail_fixture_mode(*args: object, **kwargs: object) -> None:
        raise AssertionError("real mode called the fixture-safe validator")

    monkeypatch.setattr("synthfinance.cli.validate_downstream_contract", fake_real_validation)
    monkeypatch.setattr("synthfinance.cli.validate_downstream_fixture_contract", fail_fixture_mode)

    result = runner.invoke(app, ["validate-downstream-contract"])

    assert result.exit_code == 0, result.output
    payload = yaml.safe_load(result.output)
    assert payload == {
        "status": "DATASET_CERTIFIED",
        "validation_mode": "real_dataset",
        "semantic_schema_hash": "fixture-real-hash",
        "test_status": "sealed_not_evaluated",
        "synthetic_smoke": "PASSED",
    }


def test_validate_constraints_uses_data_independent_fixtures() -> None:
    output = Path("data/processed/constraints/cli-smoke")
    result = runner.invoke(
        app,
        ["validate-constraints", "--output-root", str(output), "--json-output"],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["status"] == "CERTIFIED"
    assert payload["variables"]["total"] == 25
    assert payload["gates"]["models_trained"] == 0


def test_build_original_panel_dry_run_is_read_only(minimal_config: Path, tmp_path: Path) -> None:
    output = tmp_path / "must-not-exist"
    result = runner.invoke(
        app,
        [
            "build-original-panel",
            "--config",
            str(minimal_config),
            "--dry-run",
            "--json-output",
        ],
        env={"PROJECT_DATA_ROOT": str(output)},
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["status"] == "validated"
    assert payload["expected_rows"] == 48468
    assert payload["layout"] == "wide"
    assert not output.exists()
