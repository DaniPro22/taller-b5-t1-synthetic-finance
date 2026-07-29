"""Common command-line entrypoint for the synthetic-finance project."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml
from pydantic import ValidationError

from synthfinance import __version__
from synthfinance.diagnostics import run_doctor
from synthfinance.logging_utils import configure_logging
from synthfinance.reproducibility import seed_everything
from synthfinance.settings import (
    DEFAULT_CONFIG_PATH,
    ProjectSettings,
    SettingsLoadError,
    load_settings,
    settings_as_dict,
    settings_hash,
)

app = typer.Typer(
    add_completion=False,
    help="Shared point-in-time synthetic-finance pipeline.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)


def _load_or_exit(
    config: Path,
    *,
    seed: int | None = None,
    log_level: str | None = None,
) -> ProjectSettings:
    overrides: dict[str, Any] = {}
    if seed is not None:
        overrides["seed"] = seed
    if log_level is not None:
        overrides["log_level"] = log_level.upper()
    try:
        return load_settings(config, cli_overrides=overrides)
    except (SettingsLoadError, ValidationError) as exc:
        typer.echo(f"Configuration error: {exc}", err=True)
        raise typer.Exit(code=2) from exc


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            help="Show package version and exit.",
            is_eager=True,
        ),
    ] = False,
) -> None:
    """Expose only Phase 1 commands until later phases are authorized."""

    if version:
        typer.echo(__version__)
        raise typer.Exit()


@app.command("validate-config")
def validate_config(
    config: Annotated[
        Path,
        typer.Option(
            "--config",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            resolve_path=True,
            help="Project YAML configuration.",
        ),
    ] = DEFAULT_CONFIG_PATH,
    seed: Annotated[int | None, typer.Option("--seed", min=0, help="CLI seed override.")] = None,
    log_level: Annotated[
        str | None,
        typer.Option("--log-level", help="CLI log-level override."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json-output", help="Emit machine-readable JSON."),
    ] = False,
) -> None:
    """Validate and display the resolved config without writing any files."""

    settings = _load_or_exit(config, seed=seed, log_level=log_level)
    payload = {
        "status": "valid",
        "config_path": str(config),
        "config_hash": settings_hash(settings),
        "settings": settings_as_dict(settings),
    }
    if json_output:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        typer.echo(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).rstrip())


@app.command("doctor")
def doctor(
    config: Annotated[
        Path,
        typer.Option(
            "--config",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            resolve_path=True,
            help="Project YAML configuration.",
        ),
    ] = DEFAULT_CONFIG_PATH,
    strict_paths: Annotated[
        bool,
        typer.Option(
            "--strict-paths",
            help="Fail when a configured external path does not exist.",
        ),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json-output", help="Emit machine-readable JSON."),
    ] = False,
) -> None:
    """Check dependencies, paths, permissions, data availability and GPU read-only."""

    settings = _load_or_exit(config)
    if not json_output:
        configure_logging(settings.log_level, json_logs=settings.json_logs)
    seed_report = seed_everything(settings.seed)
    report = run_doctor(settings, strict_paths=strict_paths)
    payload = {
        **report.to_dict(),
        "config_hash": settings_hash(settings),
        "seed_report": seed_report.to_dict(),
    }
    if json_output:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        typer.echo(f"doctor: {report.status} ({report.errors} errors, {report.warnings} warnings)")
        for check in report.checks:
            typer.echo(f"[{check.status.upper():4}] {check.name}: {check.detail}")
    if report.errors:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
