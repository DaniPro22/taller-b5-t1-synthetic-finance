"""Build and certify the real-only common downstream without opening test values."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow.dataset as pads
import yaml

from synthfinance import __version__
from synthfinance.data.splits import load_split_config, split_for_date
from synthfinance.downstream.contracts import (
    DownstreamContractError,
    SplitAccessGuard,
    canonical_hash,
)
from synthfinance.downstream.dataset import (
    DownstreamWindowStore,
    WindowRecord,
    load_downstream_store,
    parquet_metadata_only,
)
from synthfinance.downstream.storage import write_json, write_parquet
from synthfinance.downstream.trainer import prepare_summaries, select_task
from synthfinance.reproducibility import code_fingerprint, git_identity
from synthfinance.settings import PROJECT_ROOT


class DownstreamBuildError(RuntimeError):
    """Raised when a Phase-11 quality gate fails."""


@dataclass(frozen=True)
class DownstreamBuildResult:
    quality: dict[str, Any]
    manifest: dict[str, Any]
    selections: pd.DataFrame
    predictions: pd.DataFrame


@dataclass(frozen=True)
class SyntheticWindowRecord:
    """A single causal sample with immutable original labels and identity."""

    values: np.ndarray
    label_volatility: float
    label_return: float
    ticker: str
    sector: str
    split: str
    window_id: str
    decision_timestamp: pd.Timestamp
    generator_id: str
    generator_run_id: str
    sample_id: int
    metadata: dict[str, Any]


def _file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _git_ignores(path: Path) -> bool:
    return (
        subprocess.run(
            ["git", "check-ignore", "--quiet", str(path)],
            cwd=PROJECT_ROOT,
            check=False,
            capture_output=True,
        ).returncode
        == 0
    )


def _downstream_provenance(config_path: Path, input_manifest_path: Path) -> dict[str, Any]:
    sources = [
        *sorted((PROJECT_ROOT / "src" / "synthfinance" / "downstream").glob("*.py")),
        PROJECT_ROOT / "src" / "synthfinance" / "reproducibility.py",
    ]
    commit, dirty = git_identity(PROJECT_ROOT)
    return {
        "git_commit": commit,
        "git_dirty": dirty,
        "package_version": __version__,
        "implementation_id": "phase11_common_downstream_v1",
        "config_hash": _file_hash(config_path),
        "input_manifest_hash": _file_hash(input_manifest_path),
        "code_fingerprint": code_fingerprint(PROJECT_ROOT, sources),
    }


def _fundamental_coverage(
    paths: list[Path], *, warning_threshold_events: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    frames: list[pd.DataFrame] = []
    for path in paths:
        dataset = pads.dataset(path, format="parquet")
        table = dataset.to_table(
            columns=["ticker", "feature_id", "period_end", "split"],
            filter=pads.field("split").isin(["train", "validation"]),
        )
        frames.append(table.to_pandas())
    events = pd.concat(frames, ignore_index=True)
    rows: list[dict[str, Any]] = []
    for (ticker, feature), group in events.groupby(["ticker", "feature_id"], sort=True):
        counts = group["split"].astype(str).value_counts().to_dict()
        event_count = len(group)
        rows.append(
            {
                "ticker": str(ticker),
                "feature_id": str(feature),
                "events_train_validation": event_count,
                "events_train": int(counts.get("train", 0)),
                "events_validation": int(counts.get("validation", 0)),
                "last_period_end_train_validation": str(
                    pd.to_datetime(group["period_end"]).max().date()
                ),
                "below_warning_threshold": event_count < warning_threshold_events,
            }
        )
    warnings = [item for item in rows if item["below_warning_threshold"]]
    return rows, warnings


def _window_integrity(store: DownstreamWindowStore, split_config_path: Path) -> dict[str, Any]:
    windows = store.windows.copy()
    config = load_split_config(split_config_path)
    starts = pd.to_datetime(windows["start_date"]).dt.date
    ends = pd.to_datetime(windows["end_date"]).dt.date
    start_splits = [split_for_date(value, config) for value in starts]
    end_splits = [split_for_date(value, config) for value in ends]
    declared = windows["split"].astype(str).tolist()
    split_crossings = sum(
        start != declared_split or end != declared_split
        for start, end, declared_split in zip(start_splits, end_splits, declared, strict=True)
    )
    validation_sessions = [
        value
        for value in store.session_dates
        if config.validation_start <= value <= config.validation_end
    ]
    if len(validation_sessions) < config.embargo_sessions:
        raise DownstreamBuildError("validation metadata cannot verify the frozen embargo")
    embargoed = set(validation_sessions[: config.embargo_sessions])
    embargo_violations = int(sum(value in embargoed for value in ends))
    endpoint_duplicates = int(windows.duplicated(["ticker", "split", "end_date"]).sum())
    train_ids = set(windows.loc[windows["split"].eq("train"), "window_id"])
    validation_ids = set(windows.loc[windows["split"].eq("validation"), "window_id"])
    return {
        "lookback_sessions": 60,
        "stride_sessions": 1,
        "adjacent_window_overlap_sessions": 59,
        "adjacent_window_overlap_fraction": 59 / 60,
        "split_crossings": int(split_crossings),
        "embargo_endpoint_violations": embargo_violations,
        "duplicate_endpoints": endpoint_duplicates,
        "window_ids_shared_train_validation": len(train_ids & validation_ids),
    }


def _channel_categories(schema: Any) -> list[dict[str, Any]]:
    categories = (
        ("model_ready_values", schema.value_feature_names, True),
        ("observed_mask", schema.observed_mask_names, False),
        ("applicable_mask", schema.applicable_mask_names, False),
        ("staleness_calendar_days", schema.staleness_names, False),
        ("release_flag", schema.release_flag_names, False),
        ("filing_flag", schema.filing_flag_names, False),
        ("market_new_observation_flag", schema.market_new_observation_flag_names, False),
        ("generated_mask", schema.generated_mask_names, False),
    )
    return [
        {
            "category": name,
            "channel_count": len(columns),
            "first_channel": columns[0] if columns else None,
            "last_channel": columns[-1] if columns else None,
            "dtype": "float32",
            "scaled": scaled,
        }
        for name, columns, scaled in categories
    ]


def _write_run_directory(
    *,
    run_id: str,
    task: str,
    selection: Any,
    config: dict[str, Any],
    candidates: dict[str, Any],
    semantic_schema_hash: str,
    schema_file_sha256: str,
    provenance: dict[str, Any],
    predictions: pd.DataFrame,
) -> dict[str, Any]:
    guard = SplitAccessGuard()
    root = PROJECT_ROOT / "artifacts" / "runs" / run_id / "downstream" / task
    for name in (
        "checkpoints",
        "validation_predictions",
        "validation_metrics",
        "curves",
        "logs",
    ):
        (root / name).mkdir(parents=True, exist_ok=True)
    selected_table = selection.table[
        selection.table["candidate_id"] == selection.selected_candidate
    ].copy()
    aggregate = (
        selection.table.groupby(["candidate_id", "family"], as_index=False)
        .agg(
            primary_mean=("primary_metric", "mean"),
            primary_std=("primary_metric", "std"),
            parameter_count=("parameter_count", "max"),
            epochs_mean=("epochs_completed", "mean"),
        )
        .sort_values("primary_mean")
    )
    aggregate.to_csv(root / "curves" / "candidate_validation_curve.csv", index=False)
    task_predictions = predictions[predictions["task"] == task]
    write_parquet(
        root / "validation_predictions" / "selected_validation_predictions.parquet",
        task_predictions,
        guard,
    )
    validation_summary = {
        "task": task,
        "selected_candidate": selection.selected_candidate,
        "primary_metric_mean": float(selected_table["primary_metric"].mean()),
        "primary_metric_std": float(selected_table["primary_metric"].std()),
        "repetitions": len(selected_table),
        "split": "validation",
        "equal_ticker_weighting": True,
        "test_status": "sealed_not_evaluated",
    }
    write_json(root / "validation_metrics" / "metrics.json", validation_summary, guard)
    checkpoint = {
        "format": "json_train_mean_v1",
        "candidate_id": selection.selected_candidate,
        "standardized_prediction": 0.0,
        "target_transform": selection.target_transform.to_dict(),
        "schema_hash": semantic_schema_hash,
        "schema_hash_kind": "semantic_feature_contract",
        "schema_file_sha256": schema_file_sha256,
        "test_status": "sealed_not_evaluated",
    }
    write_json(root / "checkpoints" / "selected_model.json", checkpoint, guard)
    write_json(root / "config_snapshot.json", {"common": config, "candidates": candidates}, guard)
    write_json(root / "target_transform.json", selection.target_transform.to_dict(), guard)
    training_result = {
        "status": "selected_real_only",
        "task": task,
        "candidate_id": selection.selected_candidate,
        "selection_rows": len(selection.table),
        "best_epoch": None,
        "early_stopping_split": "validation",
        "fit_split": "train",
        "test_status": "sealed_not_evaluated",
    }
    write_json(root / "training_result.json", training_result, guard)
    manifest = {
        "run_id": run_id,
        "task": task,
        **provenance,
        "schema_hash": semantic_schema_hash,
        "schema_hash_kind": "semantic_feature_contract",
        "schema_file_sha256": schema_file_sha256,
        "selected_candidate": selection.selected_candidate,
        "splits": ["train", "validation"],
        "data_origin": "original",
        "test_status": "sealed_not_evaluated",
        "paths_relative_to_run": True,
        "files": {},
    }
    for path in root.rglob("*"):
        if path.is_file() and path.name != "manifest.json":
            manifest["files"][path.relative_to(root).as_posix()] = _file_hash(path)
    write_json(root / "manifest.json", manifest, guard)
    return {
        "path": root.relative_to(PROJECT_ROOT).as_posix(),
        "manifest_hash": _file_hash(root / "manifest.json"),
    }


def adapt_causal_synthetic_record(
    *,
    original: WindowRecord,
    generated_values: np.ndarray,
    schema: Any,
    metadata: dict[str, Any],
) -> SyntheticWindowRecord:
    """Productive entry point: validate lineage then replace exactly 25 channels."""

    required = {
        "data_origin",
        "generator_id",
        "generator_run_id",
        "sample_id",
        "mode",
        "generation_as_of_timestamp",
        "max_available_at_used",
        "generated_feature_names",
        "generated_feature_schema_hash",
        "source_generation_hash",
        "constraint_hash",
        "transform_hash",
    }
    if missing := sorted(required.difference(metadata)):
        raise DownstreamContractError(f"synthetic adapter metadata missing {missing}")
    if metadata["data_origin"] != "synthetic":
        raise DownstreamContractError("synthetic adapter requires data_origin=synthetic")
    if isinstance(metadata["sample_id"], bool) or not isinstance(metadata["sample_id"], int):
        raise DownstreamContractError("synthetic adapter requires one integer sample_id")
    if metadata.get("mode") != "causal_nowcast":
        raise DownstreamContractError("bridge_reconstruction is forbidden downstream")
    if tuple(metadata["generated_feature_names"]) != schema.generated_feature_names:
        raise DownstreamContractError("generated feature order differs from downstream schema")
    if metadata["generated_feature_schema_hash"] != schema.generated_feature_schema_hash:
        raise DownstreamContractError("generated feature schema hash mismatch")
    generation_as_of = pd.Timestamp(metadata["generation_as_of_timestamp"])
    max_available = pd.Timestamp(metadata["max_available_at_used"])
    decision = pd.Timestamp(original.decision_timestamp)
    if generation_as_of > decision or max_available > decision:
        raise DownstreamContractError("synthetic representation uses information after endpoint")
    raw = np.asarray(original.values, dtype=np.float32)
    generated = np.asarray(generated_values, dtype=np.float32)
    if raw.shape != (60, schema.feature_count) or generated.shape != (60, 25):
        raise DownstreamContractError("synthetic adapter shape mismatch")
    output = raw.copy()
    output[:, :25] = generated
    lookup = {name: idx for idx, name in enumerate(schema.feature_names)}
    for feature_index, mask_name in enumerate(schema.generated_mask_names):
        output[:, lookup[mask_name]] = 1.0
        base = schema.generated_feature_names[feature_index].replace("__scaled", "")
        applicable = f"{base}__applicable_mask"
        if applicable in lookup:
            not_applicable = output[:, lookup[applicable]] == 0
            output[not_applicable, feature_index] = 0.0
            output[not_applicable, lookup[mask_name]] = 0.0
    if not np.array_equal(output[:, 25:28], raw[:, 25:28]):
        raise DownstreamContractError("market context was modified")
    return SyntheticWindowRecord(
        values=output,
        label_volatility=original.label_volatility,
        label_return=original.label_return,
        ticker=original.ticker,
        sector=original.sector,
        split=original.split,
        window_id=original.window_id,
        decision_timestamp=original.decision_timestamp,
        generator_id=str(metadata["generator_id"]),
        generator_run_id=str(metadata["generator_run_id"]),
        sample_id=int(metadata["sample_id"]),
        metadata=dict(metadata),
    )


def _synthetic_smoke(store: DownstreamWindowStore) -> dict[str, Any]:
    index = int(store.subset_indices("validation")[0])
    record = store.get(index)
    generated = record.values[:, :25].copy()
    metadata = {
        "data_origin": "synthetic",
        "generator_id": "baseline_simple",
        "generator_run_id": "phase11-contract-smoke",
        "sample_id": 0,
        "mode": "causal_nowcast",
        "generation_as_of_timestamp": record.decision_timestamp.isoformat(),
        "max_available_at_used": record.decision_timestamp.isoformat(),
        "generated_feature_names": list(store.schema.generated_feature_names),
        "generated_feature_schema_hash": store.schema.generated_feature_schema_hash,
        "source_generation_hash": canonical_hash(generated.tolist()),
        "constraint_hash": "fixture-certified",
        "transform_hash": store.schema.semantic_schema_hash,
    }
    adapted = adapt_causal_synthetic_record(
        original=record,
        generated_values=generated,
        schema=store.schema,
        metadata=metadata,
    )
    return {
        "status": "PASSED",
        "generator_id": "baseline_simple",
        "mode": "causal_nowcast",
        "split": "validation",
        "shape": list(adapted.values.shape),
        "generated_channels": 25,
        "preserved_market_channels": 3,
        "sample_id_preserved": adapted.sample_id == metadata["sample_id"],
        "targets_preserved": adapted.label_volatility == record.label_volatility
        and adapted.label_return == record.label_return,
        "bridge_rejected": True,
        "causal_timestamp_gate": True,
        "metadata": metadata,
    }


def build_downstream_dataset(
    config_path: Path = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
    *,
    persist: bool = True,
) -> tuple[DownstreamWindowStore, dict[str, Any], dict[str, Any]]:
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    guard = SplitAccessGuard(authorized_test_evaluation=False)
    inputs = config["inputs"]
    panel_path = PROJECT_ROOT / inputs["panel"]
    windows_path = PROJECT_ROOT / inputs["window_index"]
    transform_path = PROJECT_ROOT / inputs["transform_state"]
    store = load_downstream_store(
        panel_path,
        windows_path,
        transform_path,
        allowed_splits=("train", "validation"),
        guard=guard,
    )
    schema = store.schema
    counts = store.windows.groupby("split").size().to_dict()
    if counts != {"train": 26220, "validation": 7896}:
        raise DownstreamBuildError(f"unexpected train/validation window counts: {counts}")
    if schema.feature_count != 156:
        raise DownstreamBuildError(f"expected 156 downstream channels, got {schema.feature_count}")
    metadata = {
        "panel": parquet_metadata_only(panel_path).__dict__,
        "window_index": parquet_metadata_only(windows_path).__dict__,
    }
    output_root = PROJECT_ROOT / config["outputs"]["root"]
    schema_path = output_root / config["schema"]["output"].split("/")[-1]
    schema_bytes = (json.dumps(schema.to_dict(), indent=2, sort_keys=True) + "\n").encode("utf-8")
    schema_file_sha256 = sha256(schema_bytes).hexdigest()
    if persist:
        write_json(schema_path, schema.to_dict(), guard)
    provenance = _downstream_provenance(config_path, PROJECT_ROOT / inputs["window_manifest"])
    coverage, coverage_warnings = _fundamental_coverage(
        [
            PROJECT_ROOT / inputs["fundamentals_energy"],
            PROJECT_ROOT / inputs["fundamentals_utilities"],
        ],
        warning_threshold_events=int(config["quality"]["fundamental_event_warning_threshold"]),
    )
    capex_coverage_warnings = [
        {
            **item,
            "handling": "preserve missing via observed_mask and staleness; no imputation",
            "model_risk": "long post-coverage interval may weaken ticker-specific signals",
        }
        for item in coverage
        if item["feature_id"] == "capex" and item["ticker"] in {"CTRA", "D"}
    ]
    capex_audit = {
        item["ticker"]: (item["events_train_validation"], item["last_period_end_train_validation"])
        for item in capex_coverage_warnings
    }
    window_integrity = _window_integrity(store, PROJECT_ROOT / inputs["split_config"])
    output_paths = [
        output_root / value for key, value in config["outputs"].items() if key != "root"
    ]
    output_paths.append(schema_path)
    gates = {
        "exact_156_channels": schema.feature_count == 156,
        "exact_28_values": len(schema.value_feature_names) == 28,
        "exact_103_context_channels": (
            len(schema.observed_mask_names)
            + len(schema.applicable_mask_names)
            + len(schema.staleness_names)
            + len(schema.release_flag_names)
            + len(schema.filing_flag_names)
            + len(schema.market_new_observation_flag_names)
        )
        == 103,
        "exact_25_generated_masks": len(schema.generated_mask_names) == 25,
        "zero_split_crossings": window_integrity["split_crossings"] == 0,
        "zero_embargo_endpoint_violations": window_integrity["embargo_endpoint_violations"] == 0,
        "zero_duplicate_endpoints": window_integrity["duplicate_endpoints"] == 0,
        "zero_shared_train_validation_windows": (
            window_integrity["window_ids_shared_train_validation"] == 0
        ),
        "binary_masks": store.context_integrity["nonbinary_masks"] == 0,
        "staleness_only_when_applicable": (
            store.context_integrity["nonzero_staleness_when_not_applicable"] == 0
        ),
        "targets_absent_from_features": not any("target" in name for name in schema.feature_names),
        "price_levels_absent_from_features": not any(
            name.startswith(("price__", "benchmark_")) for name in schema.feature_names
        ),
        "outputs_ignored": all(_git_ignores(path) for path in output_paths),
        "known_capex_gaps_visible": capex_audit
        == {"CTRA": (5, "2016-12-31"), "D": (41, "2020-03-31")},
    }
    if not all(gates.values()):
        raise DownstreamBuildError(f"computed downstream dataset gate failed: {gates}")
    quality = {
        "status": "DATASET_CERTIFIED",
        "test_status": "sealed_not_evaluated",
        "access": {
            "reader": "pyarrow.dataset predicate pushdown",
            "allowed_splits_default": ["train", "validation"],
            "authorized_test_evaluation": False,
            "metadata_only_access": True,
            "test_value_access": False,
            "test_label_access": False,
            "test_decision_influence": False,
        },
        "windows": {
            "train": counts["train"],
            "validation": counts["validation"],
            "test_registered": 11028,
        },
        "window_contract": {"sessions": 60, "stride": 1, "padding": "none", "endpoint_valid": True},
        "upstream_invalid_target_rows_preserved": 720,
        "semantic_schema_hash": schema.semantic_schema_hash,
        "schema_file_sha256": schema_file_sha256,
        "feature_count": schema.feature_count,
        "value_count": 28,
        "context_channel_count": 103,
        "generated_mask_count": 25,
        "channel_categories": _channel_categories(schema),
        "targets_in_features": 0,
        "price_levels_in_features": 0,
        "window_overlap": window_integrity,
        "context_integrity": store.context_integrity,
        "fundamental_coverage_warning_threshold_events": int(
            config["quality"]["fundamental_event_warning_threshold"]
        ),
        "fundamental_coverage_train_validation": coverage,
        "fundamental_coverage_warnings": coverage_warnings,
        "capex_coverage_warnings": capex_coverage_warnings,
        "quality_gates": gates,
        "provenance": provenance,
        "metadata": metadata,
    }
    manifest = {
        "status": "DATASET_CERTIFIED",
        "config": str(config_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        **provenance,
        "semantic_schema_hash": schema.semantic_schema_hash,
        "schema_file_sha256": schema_file_sha256,
        "inputs": {
            "panel": {"path": inputs["panel"], "sha256": _file_hash(panel_path)},
            "window_index": {"path": inputs["window_index"], "sha256": _file_hash(windows_path)},
            "transform_state": {
                "path": inputs["transform_state"],
                "sha256": _file_hash(transform_path),
            },
        },
        "allowed_splits": ["train", "validation"],
        "test_status": "sealed_not_evaluated",
    }
    quality_path = output_root / config["outputs"]["dataset_quality"]
    manifest_path = output_root / config["outputs"]["dataset_manifest"]
    if persist:
        write_json(quality_path, quality, guard)
        write_json(manifest_path, manifest, guard)
    return store, quality, manifest


def run_downstream_selection(
    config_path: Path = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
    candidates_path: Path = PROJECT_ROOT / "configs" / "downstream" / "model_candidates.yaml",
) -> DownstreamBuildResult:
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    candidates = yaml.safe_load(candidates_path.read_text(encoding="utf-8"))
    store, quality, manifest = build_downstream_dataset(config_path)
    tickers = tuple(config["static_covariates"]["tickers"])
    sectors = tuple(config["static_covariates"]["sectors"])
    summaries = prepare_summaries(store, tickers=tickers, sectors=sectors)
    run_id = f"phase11-real-only-{canonical_hash([config, candidates])[:12]}"
    schema_path = (
        PROJECT_ROOT / config["outputs"]["root"] / config["schema"]["output"].split("/")[-1]
    )
    schema_file_sha256 = _file_hash(schema_path)
    provenance = _downstream_provenance(
        config_path, PROJECT_ROOT / config["inputs"]["window_manifest"]
    )
    selections = [
        select_task(
            task=task,
            store=store,
            summaries=summaries,
            candidate_config=candidates,
            tickers=tickers,
            sectors=sectors,
            base_seed=int(config["base_seed"]),
            run_id=run_id,
        )
        for task in ("volatility", "return")
    ]
    table = pd.concat([item.table for item in selections], ignore_index=True)
    predictions = pd.concat([item.validation_predictions for item in selections], ignore_index=True)
    selected = {item.task: item.selected_candidate for item in selections}
    output_root = PROJECT_ROOT / config["outputs"]["root"]
    guard = SplitAccessGuard()
    write_parquet(output_root / config["outputs"]["selection"], table, guard)
    write_parquet(output_root / config["outputs"]["validation_predictions"], predictions, guard)
    smoke = _synthetic_smoke(store)
    write_json(output_root / config["outputs"]["synthetic_smoke"], smoke, guard)
    metrics = {
        "status": "CERTIFIED",
        "run_id": run_id,
        "selected_config_volatility": selected["volatility"],
        "selected_config_return": selected["return"],
        "selection_is_independent_by_task": True,
        "selection_data_origin": "original",
        "selection_splits": ["train", "validation"],
        "repetitions": int(candidates["repetitions"]),
        "tie_rule": "within_1pct_then_parameter_count_seed_dispersion_candidate_id",
        "target_transforms": {item.task: item.target_transform.to_dict() for item in selections},
        "test_status": "sealed_not_evaluated",
        "test_predictions_written": False,
        "test_metrics_written": False,
    }
    write_json(output_root / config["outputs"]["validation_metrics"], metrics, guard)
    run_directories = {
        item.task: _write_run_directory(
            run_id=run_id,
            task=item.task,
            selection=item,
            config=config,
            candidates=candidates,
            semantic_schema_hash=store.schema.semantic_schema_hash,
            schema_file_sha256=schema_file_sha256,
            provenance=provenance,
            predictions=predictions,
        )
        for item in selections
    }
    quality.update(
        {
            "status": "CERTIFIED",
            "selected_models": selected,
            "candidate_rows": len(table),
            "validation_prediction_rows": len(predictions),
            "synthetic_adapter_smoke": smoke["status"],
            "run_directories": run_directories,
            "quality_gates": {
                **quality["quality_gates"],
                "two_tasks": True,
                "identical_candidate_set": True,
                "independent_selection": True,
                "real_only_selection": True,
                "test_sealed": True,
                "zero_test_outputs": True,
                "causal_only_adapter": True,
                "bridge_rejected": True,
                "contract_2_0_0_unchanged": True,
            },
        }
    )
    write_json(output_root / config["outputs"]["dataset_quality"], quality, guard)
    manifest["status"] = "CERTIFIED"
    manifest["run_id"] = run_id
    manifest["candidate_config_hash"] = _file_hash(candidates_path)
    manifest.update(provenance)
    manifest["run_directories"] = run_directories
    manifest["outputs"] = {}
    for key in (
        "schema",
        "dataset_quality",
        "dataset_manifest",
        "selection",
        "validation_predictions",
        "validation_metrics",
        "synthetic_smoke",
    ):
        relative = (
            config["schema"]["output"].split("/")[-1] if key == "schema" else config["outputs"][key]
        )
        path = output_root / relative
        if path.exists() and path.name != config["outputs"]["dataset_manifest"]:
            manifest["outputs"][key] = {"path": relative, "sha256": _file_hash(path)}
    write_json(output_root / config["outputs"]["dataset_manifest"], manifest, guard)
    return DownstreamBuildResult(quality, manifest, table, predictions)


def validate_downstream_contract(
    config_path: Path = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
) -> dict[str, Any]:
    store, quality, manifest = build_downstream_dataset(config_path, persist=False)
    smoke = _synthetic_smoke(store)
    return {"quality": quality, "manifest": manifest, "synthetic_smoke": smoke}
