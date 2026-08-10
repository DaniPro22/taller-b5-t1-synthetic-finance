"""Build the frozen native-frequency Macro MVP datasets and audit evidence."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from synthfinance.data.macro_ingest import RawMacroBatch
from synthfinance.data.macro_normalize import NormalizedMacroData, normalize_batches
from synthfinance.data.pit import conservative_date_available_at
from synthfinance.data.registry import MacroRegistry, macro_registry_hash
from synthfinance.data.schemas import NativeFrequency
from synthfinance.data.splits import ChronologicalSplitConfig


class MacroBuildError(RuntimeError):
    """Raised when native Macro MVP artifacts cannot be certified."""


@dataclass(frozen=True)
class MacroBuildResult:
    """Certified in-memory datasets plus quality and manifest documents."""

    observations: pd.DataFrame
    native_datasets: dict[str, pd.DataFrame]
    quality: dict[str, Any]
    manifest: dict[str, Any]


def _canonical_hash(payload: Any) -> str:
    serialized = json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def macro_run_id(
    *,
    registry: MacroRegistry,
    split_config: ChronologicalSplitConfig,
    batches: dict[str, RawMacroBatch],
    failures: dict[str, str],
    contract_version: str,
) -> str:
    """Derive a stable run identifier without local paths or credentials."""

    identity = {
        "contract_version": contract_version,
        "registry_hash": macro_registry_hash(registry),
        "split": split_config.model_dump(mode="json"),
        "raw_hashes": {series_id: batch.raw_hash for series_id, batch in sorted(batches.items())},
        "failures": dict(sorted(failures.items())),
    }
    return f"macro-mvp-{_canonical_hash(identity)[:16]}"


def _gap_count(reference_end: pd.Series, frequency: NativeFrequency) -> int:
    dates = pd.DatetimeIndex(pd.to_datetime(reference_end).drop_duplicates().sort_values())
    if len(dates) < 2:
        return 0
    if frequency is NativeFrequency.WEEKLY:
        expected = pd.date_range(dates.min(), dates.max(), freq="7D")
        return len(expected.difference(dates))
    period_frequency = {
        NativeFrequency.MONTHLY: "M",
        NativeFrequency.QUARTERLY: "Q",
    }.get(frequency)
    if period_frequency is None:
        raise MacroBuildError(f"daily frequency is forbidden: {frequency.value}")
    observed = dates.to_period(period_frequency)
    expected = pd.period_range(observed.min(), observed.max(), freq=period_frequency)
    return len(expected.difference(observed))


def _quality_entries(
    normalized: NormalizedMacroData,
    observations: pd.DataFrame,
    registry: MacroRegistry,
) -> list[dict[str, Any]]:
    reports = {report.series_id: report for report in normalized.reports}
    entries: list[dict[str, Any]] = []
    for spec in registry.entries:
        series = observations.loc[observations["series_id"] == spec.series_id]
        if series.empty:
            raise MacroBuildError(f"{spec.series_id}: no observations survive the frozen cutoff")
        report = reports[spec.series_id]
        nulls = int(series["value"].isna().sum())
        duplicates = int(series.duplicated(["series_id", "reference_end"]).sum())
        gaps = _gap_count(series["reference_end"], spec.native_frequency)
        warnings: list[str] = []
        if report.missing_value_records:
            warnings.append(f"{report.missing_value_records} source value(s) were missing")
        if gaps:
            warnings.append(f"{gaps} native period(s) are absent inside observed coverage")
        first_reference = series["reference_end"].min()
        last_reference = series["reference_end"].max()
        if first_reference > registry.period_start:
            warnings.append(
                f"coverage starts on {first_reference.isoformat()}, after frozen period_start"
            )
        if last_reference < registry.period_end:
            warnings.append(
                f"latest available reference is {last_reference.isoformat()}, before period_end"
            )
        entries.append(
            {
                "series_id": spec.series_id,
                "display_name": spec.display_name,
                "group": spec.sector_scope,
                "status": "validated",
                "source": spec.source.value,
                "source_code": spec.source_code,
                "rows": len(series),
                "coverage_start": first_reference.isoformat(),
                "coverage_end": last_reference.isoformat(),
                "native_frequency": spec.native_frequency.value,
                "unit": spec.unit,
                "nulls": nulls,
                "duplicates": duplicates,
                "gaps": gaps,
                "availability_method": spec.release_lag_policy,
                "release_lag_days": spec.release_lag_days,
                "availability_precision": spec.availability_precision,
                "vintage_policy": spec.vintage_policy,
                "raw_records": report.raw_records,
                "raw_missing_values": report.missing_value_records,
                "interpolated_rows": 0,
                "warnings": warnings,
            }
        )
    return entries


def _native_datasets(
    observations: pd.DataFrame,
    registry: MacroRegistry,
) -> dict[str, pd.DataFrame]:
    mapping = {
        "global": "macro_global_native.parquet",
        "Energy": "macro_energy_native.parquet",
        "Utilities": "macro_utilities_native.parquet",
    }
    datasets: dict[str, pd.DataFrame] = {}
    for group, filename in mapping.items():
        frame = observations.loc[observations["sector_scope"] == group].copy()
        expected_ids = {
            entry.series_id for entry in registry.entries if entry.sector_scope == group
        }
        observed_ids = set(frame["series_id"])
        if observed_ids != expected_ids or len(observed_ids) != 5:
            raise MacroBuildError(
                f"{group}: expected five isolated series, got {sorted(observed_ids)}"
            )
        if (frame["native_frequency"] == NativeFrequency.DAILY.value).any():
            raise MacroBuildError(f"{group}: daily rows are forbidden in native outputs")
        frame["is_interpolated"] = False
        datasets[filename] = frame.reset_index(drop=True)
    return datasets


def build_macro_mvp_artifacts(
    *,
    registry: MacroRegistry,
    split_config: ChronologicalSplitConfig,
    batches: dict[str, RawMacroBatch],
    failures: dict[str, str],
    output_dir: Path,
    contract_version: str,
    project_config_hash: str,
) -> MacroBuildResult:
    """Normalize, validate and atomically persist the five approved native artifacts."""

    enabled = {entry.series_id for entry in registry.enabled_entries}
    loaded = set(batches)
    failed = set(failures)
    if loaded & failed or loaded | failed != enabled:
        raise MacroBuildError(
            "loaded and failed series must form a disjoint partition of enabled registry entries"
        )
    if failures:
        rendered = "; ".join(f"{key}: {value}" for key, value in sorted(failures.items()))
        raise MacroBuildError(f"cannot certify Macro MVP with failed series: {rendered}")

    run_id = macro_run_id(
        registry=registry,
        split_config=split_config,
        batches=batches,
        failures=failures,
        contract_version=contract_version,
    )
    normalized = normalize_batches(batches, registry, run_id=run_id)
    observations = normalized.observations.copy()
    observations = observations.loc[
        (observations["reference_end"] >= registry.period_start)
        & (observations["reference_end"] <= registry.period_end)
    ].copy()
    cutoff = conservative_date_available_at(registry.period_end)
    observations = observations.loc[observations["available_at_ts"] <= cutoff].copy()
    observations = observations.sort_values(
        ["series_id", "available_at_ts", "reference_end"],
        kind="stable",
    ).reset_index(drop=True)
    if set(observations["series_id"]) != enabled:
        missing = sorted(enabled.difference(observations["series_id"]))
        raise MacroBuildError(f"series absent after frozen period/availability cutoff: {missing}")

    quality_entries = _quality_entries(normalized, observations, registry)
    blocking_quality = [
        entry
        for entry in quality_entries
        if entry["nulls"] or entry["duplicates"] or entry["interpolated_rows"]
    ]
    if blocking_quality:
        raise MacroBuildError(
            "blocking quality violations: "
            + ", ".join(str(entry["series_id"]) for entry in blocking_quality)
        )
    datasets = _native_datasets(observations, registry)
    quality: dict[str, Any] = {
        "schema_version": "1.0",
        "status": "CERTIFIED",
        "run_id": run_id,
        "contract_version": contract_version,
        "project_config_hash": project_config_hash,
        "registry_version": registry.registry_version,
        "registry_hash": macro_registry_hash(registry),
        "period_start": registry.period_start.isoformat(),
        "period_end": registry.period_end.isoformat(),
        "vintage_policy": registry.vintage_policy,
        "series_summary": {
            "total": 15,
            "global": 5,
            "Energy": 5,
            "Utilities": 5,
            "fetch_failed": 0,
        },
        "invariants": {
            "native_frequency_only": True,
            "daily_rows": 0,
            "interpolation": False,
            "groups_are_separate": True,
            "fundamentals_joined": False,
            "availability_cutoff_applied": registry.period_end.isoformat(),
        },
        "series": quality_entries,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_name = "macro_native_manifest.json"
    quality_name = "macro_native_quality.json"
    try:
        with tempfile.TemporaryDirectory(prefix=".macro-native-", dir=output_dir) as temporary:
            temporary_dir = Path(temporary)
            file_entries: dict[str, Any] = {}
            for filename, frame in datasets.items():
                path = temporary_dir / filename
                frame.to_parquet(path, index=False, engine="pyarrow")
                file_entries[filename] = {
                    "path": filename,
                    "rows": len(frame),
                    "columns": len(frame.columns),
                    "sha256": _file_sha256(path),
                    "series": sorted(frame["series_id"].unique().tolist()),
                }
            quality_path = temporary_dir / quality_name
            quality_path.write_text(
                json.dumps(quality, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            file_entries[quality_name] = {
                "path": quality_name,
                "sha256": _file_sha256(quality_path),
            }
            manifest: dict[str, Any] = {
                "schema_version": "1.0",
                "status": "CERTIFIED",
                "run_id": run_id,
                "contract_version": contract_version,
                "registry_hash": macro_registry_hash(registry),
                "period_start": registry.period_start.isoformat(),
                "period_end": registry.period_end.isoformat(),
                "vintage_policy": registry.vintage_policy,
                "files": {
                    **file_entries,
                    manifest_name: {"path": manifest_name},
                },
            }
            manifest_path = temporary_dir / manifest_name
            manifest_path.write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            for filename in (*datasets, quality_name, manifest_name):
                os.replace(temporary_dir / filename, output_dir / filename)
    except (OSError, ImportError, ValueError) as exc:
        raise MacroBuildError(f"cannot write native Macro MVP artifacts: {exc}") from exc

    return MacroBuildResult(
        observations=observations,
        native_datasets=datasets,
        quality=quality,
        manifest=manifest,
    )
