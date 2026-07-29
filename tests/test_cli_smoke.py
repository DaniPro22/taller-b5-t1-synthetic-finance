"""Smoke tests for the two commands authorized in Phase 1."""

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


def test_help_lists_only_phase_1_commands() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "doctor" in result.output
    assert "validate-config" in result.output
    assert "train-generator" not in result.output
