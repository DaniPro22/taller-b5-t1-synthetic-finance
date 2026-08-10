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
from synthfinance.constraints.base import ConstraintError
from synthfinance.constraints.projection import validate_constraint_artifacts
from synthfinance.constraints.registry import ConstraintRegistryError
from synthfinance.data.benchmark_pipeline import (
    BenchmarkBuildError,
    build_masked_benchmark_artifacts,
)
from synthfinance.data.calendars import build_civil_calendar, build_nyse_calendar
from synthfinance.data.fundamentals_adapter import (
    FundamentalsSourceError,
    resolve_sec_source_paths,
    validate_certified_sec_source,
)
from synthfinance.data.fundamentals_pipeline import (
    FundamentalsBuildError,
    build_fundamentals_pilot_artifacts,
)
from synthfinance.data.fundamentals_registry import (
    DEFAULT_FUNDAMENTALS_REGISTRY_PATH,
    FundamentalsRegistryError,
    fundamentals_registry_hash,
    load_fundamentals_registry,
)
from synthfinance.data.macro_ingest import (
    MacroIngestError,
    fetch_enabled_batches,
    load_fixture_batches,
    load_source_credentials,
)
from synthfinance.data.macro_normalize import MacroNormalizationError
from synthfinance.data.macro_pipeline import MacroBuildError, build_macro_mvp_artifacts
from synthfinance.data.market_ingest import (
    MarketIngestError,
    fetch_market_history,
    load_market_fixture,
    load_tiingo_api_key,
)
from synthfinance.data.market_pipeline import MarketBuildError, build_market_artifacts
from synthfinance.data.market_registry import (
    DEFAULT_MARKET_SOURCE_PATH,
    DEFAULT_MARKET_TARGET_PATH,
    DEFAULT_MARKET_UNIVERSE_PATH,
    MarketRegistryError,
    load_market_source,
    load_market_targets,
    load_market_universe,
)
from synthfinance.data.market_registry import (
    config_hash as market_config_hash,
)
from synthfinance.data.panel_pipeline import PanelBuildError, build_original_panel_artifacts
from synthfinance.data.panel_registry import (
    DEFAULT_PANEL_REGISTRY_PATH,
    PanelRegistryError,
    load_panel_registry,
    panel_registry_hash,
)
from synthfinance.data.registry import (
    DEFAULT_MACRO_REGISTRY_PATH,
    RegistryError,
    load_macro_registry,
    macro_registry_hash,
)
from synthfinance.data.splits import (
    DEFAULT_SPLIT_CONFIG_PATH,
    SplitConfigError,
    load_split_config,
)
from synthfinance.data.transformations import (
    TransformBuildError,
    build_transformed_panel_artifacts,
)
from synthfinance.data.validation import DataContractError
from synthfinance.data.windows import WindowBuildError, build_window_artifacts
from synthfinance.diagnostics import run_doctor
from synthfinance.downstream.pipeline import (
    DownstreamBuildError,
    build_downstream_dataset,
    run_downstream_selection,
    run_downstream_utility_audit,
    validate_downstream_contract,
    validate_downstream_fixture_contract,
)
from synthfinance.logging_utils import configure_logging
from synthfinance.models.baseline.pipeline import BaselineBuildError, build_simple_baseline
from synthfinance.models.validation import validate_generator_contract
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


@app.command("build-downstream-dataset")
def build_downstream_dataset_command(
    config: Annotated[
        Path,
        typer.Option("--config", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
) -> None:
    """Build only the sealed train/validation 60-session downstream contract."""

    try:
        _, quality, _ = build_downstream_dataset(config)
    except (DownstreamBuildError, OSError, ValueError) as exc:
        typer.echo(f"Downstream dataset build error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(yaml.safe_dump(quality, sort_keys=False).rstrip())


@app.command("select-downstream-models")
def select_downstream_models_command(
    config: Annotated[
        Path,
        typer.Option("--config", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
    candidates: Annotated[
        Path,
        typer.Option("--candidates", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "downstream" / "model_candidates.yaml",
) -> None:
    """Select both real-only downstream tasks without materializing test."""

    try:
        result = run_downstream_selection(config, candidates)
    except (DownstreamBuildError, OSError, ValueError, RuntimeError) as exc:
        typer.echo(f"Downstream selection error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(
        yaml.safe_dump(
            {
                "status": result.quality["status"],
                "selected": result.quality["selected_models"],
                "test_status": result.quality["test_status"],
            },
            sort_keys=False,
        ).rstrip()
    )


@app.command("validate-downstream-contract")
def validate_downstream_contract_command(
    config: Annotated[
        Path,
        typer.Option("--config", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
    fixture_safe: Annotated[
        bool,
        typer.Option(
            "--fixture-safe",
            help="Validate only the offline structural contract; never certify the real dataset.",
        ),
    ] = False,
) -> None:
    """Validate either real downstream artifacts or the explicit offline fixture."""

    try:
        if fixture_safe:
            summary = validate_downstream_fixture_contract(config)
        else:
            result = validate_downstream_contract(config)
            summary = {
                "status": result["quality"]["status"],
                "validation_mode": "real_dataset",
                "semantic_schema_hash": result["quality"]["semantic_schema_hash"],
                "test_status": result["quality"]["test_status"],
                "synthetic_smoke": result["synthetic_smoke"]["status"],
            }
    except (DownstreamBuildError, OSError, ValueError) as exc:
        typer.echo(f"Downstream contract error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(yaml.safe_dump(summary, sort_keys=False).rstrip())


@app.command("audit-downstream-utility")
def audit_downstream_utility_command(
    config: Annotated[
        Path,
        typer.Option("--config", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
    candidates: Annotated[
        Path,
        typer.Option("--candidates", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "downstream" / "model_candidates.yaml",
) -> None:
    """Audit fixed feature-dependent probes and causal persistence without test."""

    try:
        result = run_downstream_utility_audit(config, candidates)
    except (DownstreamBuildError, OSError, ValueError, RuntimeError) as exc:
        typer.echo(f"Downstream utility audit error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(yaml.safe_dump(result, sort_keys=False).rstrip())


@app.command("build-simple-baseline")
def build_simple_baseline_command(
    config: Annotated[
        Path,
        typer.Option("--config", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "models" / "baseline.yaml",
) -> None:
    """Build the Phase-10 civil reference generator certification artifacts."""

    try:
        result = build_simple_baseline(config)
    except (BaselineBuildError, OSError, ValueError, RuntimeError) as exc:
        typer.echo(f"Simple baseline build error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(
        yaml.safe_dump(
            {
                "status": result.quality["status"],
                "civil_windows": result.quality["civil_windows"],
                "selected_noise_multiplier": result.calibration.selected_noise_multiplier,
                "input_shape": result.smoke["input_shape"],
                "output_shape": result.smoke["output_shape"],
            },
            sort_keys=False,
        ).rstrip()
    )


@app.command("validate-generator-contract")
def validate_generator_contract_command(
    json_output: Annotated[
        bool,
        typer.Option("--json-output", help="Emit machine-readable certification metadata."),
    ] = False,
) -> None:
    """Certify the framework-neutral generator boundary using fixtures only."""

    try:
        result = validate_generator_contract()
    except (OSError, ValueError, RuntimeError) as exc:
        typer.echo(f"Generator contract validation error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    payload = {
        "status": result["quality"]["status"],
        "contract_version": result["quality"]["contract_version"],
        "batch_shape": result["smoke"]["batch_shape"],
        "generated_shape": result["smoke"]["generated_shape"],
        "input_feature_schema_hash": result["smoke"]["input_feature_schema_hash"],
        "generated_feature_schema_hash": result["smoke"]["generated_feature_schema_hash"],
    }
    if json_output:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        typer.echo(yaml.safe_dump(payload, sort_keys=False).rstrip())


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


@app.command("build-market-targets")
def build_market_targets(
    config: Annotated[
        Path, typer.Option("--config", exists=True, dir_okay=False)
    ] = DEFAULT_CONFIG_PATH,
    universe_path: Annotated[
        Path, typer.Option("--universe", exists=True, dir_okay=False)
    ] = DEFAULT_MARKET_UNIVERSE_PATH,
    source_path: Annotated[
        Path, typer.Option("--source-config", exists=True, dir_okay=False)
    ] = DEFAULT_MARKET_SOURCE_PATH,
    target_path: Annotated[
        Path, typer.Option("--target-config", exists=True, dir_okay=False)
    ] = DEFAULT_MARKET_TARGET_PATH,
    split_config: Annotated[
        Path, typer.Option("--split-config", exists=True, dir_okay=False)
    ] = DEFAULT_SPLIT_CONFIG_PATH,
    fixture: Annotated[Path | None, typer.Option("--fixture", exists=True, dir_okay=False)] = None,
    output_root: Annotated[Path | None, typer.Option("--output-root", file_okay=False)] = None,
    sample_path: Annotated[Path | None, typer.Option("--sample-path", dir_okay=False)] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
    json_output: Annotated[bool, typer.Option("--json-output")] = False,
) -> None:
    """Build frozen Tiingo EOD prices, decision calendar and 20-session targets."""

    settings = _load_or_exit(config)
    try:
        universe = load_market_universe(universe_path)
        source = load_market_source(source_path)
        target = load_market_targets(target_path)
        splits = load_split_config(split_config)
    except (MarketRegistryError, SplitConfigError, ValidationError) as exc:
        typer.echo(f"Market configuration error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    api_key = load_tiingo_api_key()
    preview = {
        "status": "validated" if dry_run else "building",
        "registry_version": universe.registry_version,
        "registry_hash": market_config_hash(universe),
        "symbols": len(universe.enabled_symbols),
        "targets": len(universe.target_symbols),
        "benchmarks": len(universe.enabled_symbols) - len(universe.target_symbols),
        "source_mode": "fixture" if fixture else "live",
        "tiingo_api_key_configured": api_key is not None,
        "dry_run": dry_run,
    }
    if dry_run:
        if json_output:
            typer.echo(json.dumps(preview, indent=2, sort_keys=True))
        else:
            typer.echo(yaml.safe_dump(preview, sort_keys=False).rstrip())
        return
    if fixture is None and api_key is None:
        typer.echo("Market build error: TIINGO_API_KEY is not configured", err=True)
        raise typer.Exit(code=2)
    try:
        batches = (
            load_market_fixture(fixture, universe, source)
            if fixture is not None
            else fetch_market_history(universe, source, api_key=api_key or "")
        )
        data_root = settings.paths.project_data_root or PROJECT_ROOT / "data"
        selected_output = output_root or data_root / "processed" / "market"
        selected_sample = (
            sample_path or PROJECT_ROOT / "data" / "sample" / "market_targets_sample.csv"
        )
        result = build_market_artifacts(
            universe=universe,
            source_config=source,
            target_config=target,
            split_config=splits,
            batches=batches,
            output_root=selected_output,
            sample_path=selected_sample,
            contract_version=settings.contract_version,
            project_config_hash=settings_hash(settings),
        )
    except (MarketIngestError, MarketBuildError, ValueError, OSError) as exc:
        typer.echo(f"Market build error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    payload = {
        **preview,
        "status": result.quality["status"],
        "run_id": result.manifest["run_id"],
        "summary": result.quality["summary"],
        "files": result.manifest["files"],
        "sample_rows": len(result.sample),
        "dry_run": False,
    }
    if json_output:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        typer.echo(yaml.safe_dump(payload, sort_keys=False).rstrip())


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


@app.command("build-macro-mvp")
def build_macro_mvp(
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
    registry_path: Annotated[
        Path,
        typer.Option(
            "--registry",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            resolve_path=True,
            help="Frozen Macro MVP registry YAML.",
        ),
    ] = DEFAULT_MACRO_REGISTRY_PATH,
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
    fixture: Annotated[
        Path | None,
        typer.Option(
            "--fixture",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            resolve_path=True,
            help="Offline raw fixture JSON; disables network access.",
        ),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            file_okay=False,
            dir_okay=True,
            resolve_path=True,
            help="Destination; defaults to PROJECT_DATA_ROOT/processed/macro.",
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run", help="Validate registry and credentials without fetching/writing."
        ),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json-output", help="Emit machine-readable JSON."),
    ] = False,
) -> None:
    """Build the frozen global, Energy and Utilities native macro datasets."""

    settings = _load_or_exit(config)
    try:
        registry = load_macro_registry(registry_path)
        splits = load_split_config(split_config)
        credentials = load_source_credentials()
    except (RegistryError, SplitConfigError, ValidationError) as exc:
        typer.echo(f"Macro MVP configuration error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    preview: dict[str, Any] = {
        "status": "validated" if dry_run else "building",
        "contract_version": settings.contract_version,
        "registry_version": registry.registry_version,
        "registry_hash": macro_registry_hash(registry),
        "series": {
            "frozen_total": len(registry.entries),
            "enabled": len(registry.enabled_entries),
            "blocked": len(registry.blocked_entries),
            "blocked_ids": [entry.series_id for entry in registry.blocked_entries],
        },
        "credentials": {
            "fred_api_key_configured": credentials.fred_api_key is not None,
            "eia_api_key_configured": credentials.eia_api_key is not None,
        },
        "source_mode": "fixture" if fixture is not None else "live",
        "dry_run": dry_run,
    }
    if dry_run:
        if json_output:
            typer.echo(json.dumps(preview, indent=2, sort_keys=True))
        else:
            typer.echo(yaml.safe_dump(preview, sort_keys=False, allow_unicode=True).rstrip())
        return

    try:
        if fixture is not None:
            batches = load_fixture_batches(fixture, registry)
            missing = sorted(
                {entry.series_id for entry in registry.enabled_entries}.difference(batches)
            )
            failures = {
                series_id: "enabled series is absent from the offline fixture"
                for series_id in missing
            }
            if failures:
                rendered = ", ".join(missing)
                raise MacroIngestError(
                    f"offline fixture omits enabled Macro MVP series: {rendered}"
                )
        else:
            batches, failures = fetch_enabled_batches(
                registry,
                credentials=credentials,
                start=registry.period_start,
                end=registry.period_end,
                allow_partial=False,
            )
        if not batches:
            raise MacroIngestError("no enabled Macro MVP series could be loaded")
        data_root = settings.paths.project_data_root or PROJECT_ROOT / "data"
        selected_output_dir = output_dir or data_root / "processed" / "macro" / "native"
        result = build_macro_mvp_artifacts(
            registry=registry,
            split_config=splits,
            batches=batches,
            failures=failures,
            output_dir=selected_output_dir,
            contract_version=settings.contract_version,
            project_config_hash=settings_hash(settings),
        )
    except (
        MacroIngestError,
        MacroNormalizationError,
        MacroBuildError,
        DataContractError,
    ) as exc:
        typer.echo(f"Macro MVP build error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    payload = {
        **preview,
        "status": result.manifest["status"],
        "run_id": result.manifest["run_id"],
        "files": result.manifest["files"],
        "series": result.quality["series_summary"],
        "dry_run": False,
    }
    if json_output:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        typer.echo(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).rstrip())


@app.command("build-fundamentals-pilot")
def build_fundamentals_pilot(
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
    registry_path: Annotated[
        Path,
        typer.Option(
            "--registry",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            resolve_path=True,
            help="Frozen fundamentals pilot registry YAML.",
        ),
    ] = DEFAULT_FUNDAMENTALS_REGISTRY_PATH,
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
            help="Destination; defaults to PROJECT_DATA_ROOT/processed/fundamentals/native.",
        ),
    ] = None,
    sample_path: Annotated[
        Path | None,
        typer.Option(
            "--sample-path",
            file_okay=True,
            dir_okay=False,
            resolve_path=True,
            help="Small shareable CSV; defaults to data/sample/fundamentals_pilot_sample.csv.",
        ),
    ] = None,
    bundle_dir: Annotated[
        Path | None,
        typer.Option(
            "--bundle-dir",
            file_okay=False,
            dir_okay=True,
            resolve_path=True,
            help="Ignored local handoff bundle destination.",
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Validate registry and source paths without writing."),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json-output", help="Emit machine-readable JSON."),
    ] = False,
) -> None:
    """Build the frozen Energy and Utilities native filing-event datasets."""

    settings = _load_or_exit(config)
    try:
        registry = load_fundamentals_registry(registry_path)
        splits = load_split_config(split_config)
        sec_config = PROJECT_ROOT / registry.source.source_config
        paths = resolve_sec_source_paths(sec_config)
        bundle = validate_certified_sec_source(paths, sec_config)
    except (
        FundamentalsRegistryError,
        FundamentalsSourceError,
        SplitConfigError,
        ValidationError,
    ) as exc:
        typer.echo(f"Fundamentals pilot configuration error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    preview: dict[str, Any] = {
        "status": "validated" if dry_run else "building",
        "contract_version": settings.contract_version,
        "registry_version": registry.registry_version,
        "registry_hash": fundamentals_registry_hash(registry),
        "selection": {
            "companies": len(registry.companies),
            "Energy": sum(item.sector == "Energy" for item in registry.companies),
            "Utilities": sum(item.sector == "Utilities" for item in registry.companies),
            "features": len(registry.features),
        },
        "source": {
            "access_mode": "read_only",
            "shape": list(bundle.interface.shape),
            "allowlisted_features": len(bundle.feature_contract["trainable_feature_columns"]),
        },
        "dry_run": dry_run,
    }
    if dry_run:
        if json_output:
            typer.echo(json.dumps(preview, indent=2, sort_keys=True))
        else:
            typer.echo(yaml.safe_dump(preview, sort_keys=False, allow_unicode=True).rstrip())
        return

    data_root = settings.paths.project_data_root or PROJECT_ROOT / "data"
    selected_output_dir = output_dir or data_root / "processed" / "fundamentals" / "native"
    selected_sample_path = (
        sample_path or PROJECT_ROOT / "data" / "sample" / "fundamentals_pilot_sample.csv"
    )
    selected_bundle_dir = (
        bundle_dir
        or data_root
        / "processed"
        / "fundamentals"
        / "bundle"
        / f"fundamentals-pilot-{registry.registry_version}"
    )
    try:
        result = build_fundamentals_pilot_artifacts(
            bundle=bundle,
            registry=registry,
            split_config=splits,
            output_dir=selected_output_dir,
            sample_path=selected_sample_path,
            bundle_dir=selected_bundle_dir,
            registry_path=registry_path,
            contract_version=settings.contract_version,
            project_config_hash=settings_hash(settings),
        )
    except (FundamentalsBuildError, FundamentalsSourceError) as exc:
        typer.echo(f"Fundamentals pilot build error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    payload = {
        **preview,
        "status": result.quality["status"],
        "run_id": result.manifest["run_id"],
        "files": result.manifest["files"],
        "summary": result.quality["summary"],
        "sample": {
            "path": str(selected_sample_path.relative_to(PROJECT_ROOT))
            if selected_sample_path.is_relative_to(PROJECT_ROOT)
            else selected_sample_path.name,
            "rows": len(result.sample),
        },
        "bundle": {
            "directory": selected_bundle_dir.name,
            "files": sorted(path.name for path in selected_bundle_dir.iterdir()),
        },
        "dry_run": False,
    }
    if json_output:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        typer.echo(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).rstrip())


@app.command("build-original-panel")
def build_original_panel(
    config: Annotated[
        Path,
        typer.Option("--config", exists=True, file_okay=True, dir_okay=False, readable=True),
    ] = DEFAULT_CONFIG_PATH,
    registry_path: Annotated[
        Path,
        typer.Option("--registry", exists=True, file_okay=True, dir_okay=False, readable=True),
    ] = DEFAULT_PANEL_REGISTRY_PATH,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
    json_output: Annotated[bool, typer.Option("--json-output")] = False,
) -> None:
    """Build the certified wide original panel from certified local products."""

    settings = _load_or_exit(config)
    try:
        registry = load_panel_registry(registry_path)
    except (PanelRegistryError, ValidationError) as exc:
        typer.echo(f"Original panel configuration error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    preview: dict[str, Any] = {
        "status": "validated" if dry_run else "building",
        "registry_version": registry.registry_version,
        "registry_hash": panel_registry_hash(registry),
        "layout": "wide",
        "expected_rows": registry.expected_rows,
        "expected_tickers": registry.expected_tickers,
        "expected_sessions": registry.expected_sessions,
        "dry_run": dry_run,
    }
    if dry_run:
        typer.echo(
            json.dumps(preview, indent=2, sort_keys=True)
            if json_output
            else yaml.safe_dump(preview, sort_keys=False).rstrip()
        )
        return
    try:
        result = build_original_panel_artifacts(
            registry=registry,
            contract_version=settings.contract_version,
            project_config_hash=settings_hash(settings),
        )
    except (PanelBuildError, OSError, ValueError) as exc:
        typer.echo(f"Original panel build error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    payload = {
        **preview,
        "status": result.quality["status"],
        "run_id": result.manifest["run_id"],
        "summary": result.quality["summary"],
        "files": result.manifest["files"],
        "sample_rows": len(result.sample),
        "dry_run": False,
    }
    typer.echo(
        json.dumps(payload, indent=2, sort_keys=True)
        if json_output
        else yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).rstrip()
    )


@app.command("build-common-windows")
def build_common_windows(
    transform_config: Annotated[
        Path,
        typer.Option("--transform-config", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "data" / "panel_transforms.yaml",
    window_config: Annotated[
        Path,
        typer.Option("--window-config", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "windows" / "common.yaml",
) -> None:
    """Build train-only transformed panel and split-safe window indices."""

    try:
        transformed = build_transformed_panel_artifacts(transform_config)
        windows = build_window_artifacts(window_config)
    except (TransformBuildError, WindowBuildError, OSError, ValueError) as exc:
        typer.echo(f"Phase 7 common-window build error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(
        yaml.safe_dump(
            {
                "status": "CERTIFIED",
                "transformed_panel": {
                    "rows": len(transformed.panel),
                    "columns": len(transformed.panel.columns),
                },
                "generative_windows": windows.quality["generative"]["by_split"],
                "downstream_windows": windows.quality["downstream"]["by_split"],
            },
            sort_keys=False,
        ).rstrip()
    )


@app.command("build-masked-benchmark")
def build_masked_benchmark(
    benchmark_config: Annotated[
        Path,
        typer.Option("--config", exists=True, file_okay=True, dir_okay=False),
    ] = PROJECT_ROOT / "configs" / "benchmark" / "masked_daily.yaml",
) -> None:
    """Build the deterministic masked daily benchmark and frozen test manifest."""

    try:
        result = build_masked_benchmark_artifacts(benchmark_config)
    except (BenchmarkBuildError, OSError, ValueError) as exc:
        typer.echo(f"Phase 7 benchmark build error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(
        yaml.safe_dump(
            {
                "status": result.quality["status"],
                "truth_rows": len(result.truth),
                "masked_rows": len(result.masked),
                "mask_rows": len(result.masks),
                "test_manifest_hash": result.test_manifest["manifest_hash"],
            },
            sort_keys=False,
        ).rstrip()
    )


@app.command("validate-constraints")
def validate_constraints(
    output_root: Annotated[
        Path | None,
        typer.Option(
            "--output-root",
            file_okay=False,
            dir_okay=True,
            resolve_path=True,
            help="Destination; defaults to data/processed/constraints.",
        ),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json-output", help="Emit machine-readable JSON."),
    ] = False,
) -> None:
    """Validate all 25 constraints with deterministic, data-independent fixtures."""

    try:
        result = validate_constraint_artifacts(output_root)
    except (ConstraintError, ConstraintRegistryError, OSError, ValueError) as exc:
        typer.echo(f"Constraint validation error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    payload = {
        "status": result.quality["status"],
        "variables": result.quality["registry"],
        "fixtures": result.quality["fixtures"],
        "gates": result.quality["gates"],
        "files": result.manifest["files"],
    }
    typer.echo(
        json.dumps(payload, indent=2, sort_keys=True)
        if json_output
        else yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).rstrip()
    )


if __name__ == "__main__":
    app()
