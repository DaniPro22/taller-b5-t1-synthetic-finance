"""Orchestrate reproducible Macro MVP canonical artifacts and audit evidence."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from synthfinance.data.macro_ingest import RawMacroBatch
from synthfinance.data.macro_normalize import (
    NormalizedMacroData,
    build_macro_daily_state,
    normalize_batches,
)
from synthfinance.data.pit import conservative_date_available_at
from synthfinance.data.registry import MacroRegistry, macro_registry_hash
from synthfinance.data.splits import ChronologicalSplitConfig


class MacroBuildError(RuntimeError):
    """Raised when Macro MVP artifacts cannot be built atomically enough for audit."""


@dataclass(frozen=True)
class MacroBuildResult:
    """In-memory result plus the machine-readable manifest written to disk."""

    observations: pd.DataFrame
    daily_state: pd.DataFrame
    audit: dict[str, Any]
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


def _coverage(
    normalized: NormalizedMacroData,
    registry: MacroRegistry,
    failures: dict[str, str],
) -> list[dict[str, Any]]:
    observations = normalized.observations
    reports = {report.series_id: report for report in normalized.reports}
    entries: list[dict[str, Any]] = []
    for spec in registry.entries:
        if not spec.enabled:
            entries.append(
                {
                    "series_id": spec.series_id,
                    "status": "blocked",
                    "source": spec.source.value,
                    "source_code": spec.source_code,
                    "reason": spec.blocked_reason,
                    "rows": 0,
                }
            )
            continue
        if spec.series_id in failures:
            entries.append(
                {
                    "series_id": spec.series_id,
                    "status": "fetch_failed",
                    "source": spec.source.value,
                    "source_code": spec.source_code,
                    "reason": failures[spec.series_id],
                    "rows": 0,
                }
            )
            continue
        series = observations.loc[observations["series_id"] == spec.series_id]
        report = reports[spec.series_id]
        entries.append(
            {
                "series_id": spec.series_id,
                "status": "normalized",
                "source": spec.source.value,
                "source_code": spec.source_code,
                "rows": len(series),
                "reference_start": series["reference_start"].min().isoformat(),
                "reference_end": series["reference_end"].max().isoformat(),
                "available_start": series["available_at_ts"].min().isoformat(),
                "available_end": series["available_at_ts"].max().isoformat(),
                **report.to_dict(),
            }
        )
    return entries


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
    """Normalize, validate and persist canonical Parquet plus JSON audit artifacts."""

    enabled = {entry.series_id for entry in registry.enabled_entries}
    loaded = set(batches)
    failed = set(failures)
    if loaded & failed or loaded | failed != enabled:
        raise MacroBuildError(
            "loaded and failed series must form a disjoint partition of enabled registry entries"
        )
    run_id = macro_run_id(
        registry=registry,
        split_config=split_config,
        batches=batches,
        failures=failures,
        contract_version=contract_version,
    )
    normalized = normalize_batches(batches, registry, run_id=run_id)
    horizon_end = conservative_date_available_at(split_config.test_end)
    beyond_horizon = normalized.observations["available_at_ts"] > horizon_end
    if beyond_horizon.any():
        raise MacroBuildError(
            f"{int(beyond_horizon.sum())} observation(s) became available after test_end"
        )
    daily_state = build_macro_daily_state(
        normalized.observations,
        registry,
        split_config=split_config,
    )
    coverage = _coverage(normalized, registry, failures)
    status = "BUILT_PARTIAL" if failures else "BUILT_WITH_BLOCKED_SERIES"
    audit: dict[str, Any] = {
        "schema_version": "1.0",
        "run_id": run_id,
        "status": status,
        "contract_version": contract_version,
        "project_config_hash": project_config_hash,
        "registry_version": registry.registry_version,
        "registry_hash": macro_registry_hash(registry),
        "split": split_config.model_dump(mode="json"),
        "series_summary": {
            "frozen_total": len(registry.entries),
            "enabled": len(registry.enabled_entries),
            "blocked": len(registry.blocked_entries),
            "normalized": len(batches),
            "fetch_failed": len(failures),
        },
        "series": coverage,
        "canonical_rows": {
            "macro_observations_pit": len(normalized.observations),
            "macro_daily_state_pit": len(daily_state),
        },
        "pit_policy": {
            "availability_source": ("ALFRED vintage_date decoded from output_type=2 dynamic keys"),
            "date_only_policy": "end_of_day America/New_York converted to UTC",
            "invariant": "available_at_ts <= decision_timestamp",
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    observations_path = output_dir / "macro_observations_pit.parquet"
    daily_state_path = output_dir / "macro_daily_state_pit.parquet"
    audit_path = output_dir / "macro_mvp_audit.json"
    manifest_path = output_dir / "macro_mvp_manifest.json"
    try:
        normalized.observations.to_parquet(observations_path, index=False, engine="pyarrow")
        daily_state.to_parquet(daily_state_path, index=False, engine="pyarrow")
        audit_path.write_text(
            json.dumps(audit, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        manifest: dict[str, Any] = {
            "schema_version": "1.0",
            "run_id": run_id,
            "status": status,
            "contract_version": contract_version,
            "registry_hash": macro_registry_hash(registry),
            "files": {
                "macro_observations_pit": {
                    "path": observations_path.name,
                    "rows": len(normalized.observations),
                    "columns": len(normalized.observations.columns),
                    "sha256": _file_sha256(observations_path),
                },
                "macro_daily_state_pit": {
                    "path": daily_state_path.name,
                    "rows": len(daily_state),
                    "columns": len(daily_state.columns),
                    "sha256": _file_sha256(daily_state_path),
                },
                "audit": {
                    "path": audit_path.name,
                    "sha256": _file_sha256(audit_path),
                },
                "manifest": {"path": manifest_path.name},
            },
        }
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except (OSError, ImportError, ValueError) as exc:
        raise MacroBuildError(f"cannot write Macro MVP artifacts: {exc}") from exc

    return MacroBuildResult(
        observations=normalized.observations,
        daily_state=daily_state,
        audit=audit,
        manifest=manifest,
    )
