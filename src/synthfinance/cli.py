"""Common command-line entrypoint for the synthetic-finance project."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml
from pydantic import ValidationError

from synthfinance import __version__
from synthfinance.data.calendars import build_civil_calendar, build_nyse_calendar
from synthfinance.data.splits import (
    DEFAULT_SPLIT_CONFIG_PATH,
    SplitConfigError,
    load_split_config,
)
from synthfinance.diagnostics import run_doctor
from synthfinance.logging_utils import configure_logging
from synthfinance.reproducibility import seed_everything
from synthfinance.settings import (
    DEFAULT_CONFIG_PATH,
    PROJECT_ROOT,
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
    """Expose commands implemented through the current common-base phase."""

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


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@app.command("build-calendars")
def build_calendars(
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
    split_config: Annotated[
        Path,
        typer.Option(
            "--split-config",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            resolve_path=True,
            help="Frozen chronological split YAML.",
        ),
    ] = DEFAULT_SPLIT_CONFIG_PATH,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            file_okay=False,
            dir_okay=True,
            resolve_path=True,
            help="Destination; defaults to PROJECT_DATA_ROOT/processed/calendars.",
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Validate and summarize without writing files."),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json-output", help="Emit machine-readable JSON."),
    ] = False,
) -> None:
    """Build deterministic civil-day and NYSE calendars for the frozen horizon."""

    settings = _load_or_exit(config)
    try:
        splits = load_split_config(split_config)
        civil = build_civil_calendar(splits.train_start, splits.test_end)
        nyse = build_nyse_calendar(splits.train_start, splits.test_end)
    except (SplitConfigError, ValidationError, ValueError) as exc:
        typer.echo(f"Calendar build error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    payload: dict[str, Any] = {
        "status": "validated" if dry_run else "built",
        "contract_version": settings.contract_version,
        "project_config_hash": settings_hash(settings),
        "split_config": splits.model_dump(mode="json"),
        "calendar_daily": {
            "id": settings.calendar_daily,
            "rows": len(civil),
            "start": civil["date"].iloc[0].isoformat(),
            "end": civil["date"].iloc[-1].isoformat(),
        },
        "calendar_market": {
            "id": settings.calendar_market,
            "rows": len(nyse),
            "start": nyse["session_date"].iloc[0].isoformat(),
            "end": nyse["session_date"].iloc[-1].isoformat(),
        },
        "dry_run": dry_run,
    }

    if not dry_run:
        data_root = settings.paths.project_data_root or PROJECT_ROOT / "data"
        selected_output_dir = output_dir or data_root / "processed" / "calendars"
        selected_output_dir.mkdir(parents=True, exist_ok=True)
        civil_path = selected_output_dir / "calendar_daily.csv"
        nyse_path = selected_output_dir / "calendar_nyse.csv"
        manifest_path = selected_output_dir / "calendar_manifest.json"
        civil.to_csv(civil_path, index=False, lineterminator="\n")
        nyse.to_csv(nyse_path, index=False, lineterminator="\n")
        payload["files"] = {
            "calendar_daily": {
                "path": civil_path.name,
                "sha256": _file_sha256(civil_path),
            },
            "calendar_nyse": {
                "path": nyse_path.name,
                "sha256": _file_sha256(nyse_path),
            },
            "manifest": {"path": manifest_path.name},
        }
        manifest_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    if json_output:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        typer.echo(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).rstrip())


if __name__ == "__main__":
    app()
