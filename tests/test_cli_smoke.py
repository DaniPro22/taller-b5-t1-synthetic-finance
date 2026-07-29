"""Smoke tests for commands implemented through Phase 2."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from synthfinance.cli import app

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


def test_help_lists_commands_through_phase_2() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "doctor" in result.output
    assert "validate-config" in result.output
    assert "build-calendars" in result.output
    assert "train-generator" not in result.output
