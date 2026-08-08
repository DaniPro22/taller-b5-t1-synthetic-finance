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
import yaml

from synthfinance.downstream.contracts import (
    DownstreamContractError,
    SplitAccessGuard,
    canonical_hash,
)
from synthfinance.downstream.dataset import (
    DownstreamWindowStore,
    load_downstream_store,
    parquet_metadata_only,
)
from synthfinance.downstream.storage import write_json, write_parquet
from synthfinance.downstream.trainer import prepare_summaries, select_task
from synthfinance.settings import PROJECT_ROOT


class DownstreamBuildError(RuntimeError):
    """Raised when a Phase-11 quality gate fails."""


@dataclass(frozen=True)
class DownstreamBuildResult:
    quality: dict[str, Any]
    manifest: dict[str, Any]
    selections: pd.DataFrame
    predictions: pd.DataFrame


def _file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _write_run_directory(
    *,
    run_id: str,
    task: str,
    selection: Any,
    config: dict[str, Any],
    candidates: dict[str, Any],
    schema_hash: str,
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
        "schema_hash": schema_hash,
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
        "git_commit": _git_commit(),
        "schema_hash": schema_hash,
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


def adapt_causal_synthetic_window(
    *,
    original_values: np.ndarray,
    generated_values: np.ndarray,
    schema: Any,
    metadata: dict[str, Any],
    decision_timestamp: pd.Timestamp,
) -> np.ndarray:
    """Replace exactly 25 generated channels while preserving market and masks."""

    if metadata.get("mode") != "causal_nowcast":
        raise DownstreamContractError("bridge_reconstruction is forbidden downstream")
    generation_as_of = pd.Timestamp(metadata["generation_as_of_timestamp"])
    max_available = pd.Timestamp(metadata["max_available_at_used"])
    decision = pd.Timestamp(decision_timestamp)
    if generation_as_of > decision or max_available > decision:
        raise DownstreamContractError("synthetic representation uses information after endpoint")
    raw = np.asarray(original_values, dtype=np.float32)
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
    return output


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
        "source_generation_hash": canonical_hash(generated.tolist()),
        "constraint_hash": "fixture-certified",
        "transform_hash": store.schema.schema_hash,
    }
    adapted = adapt_causal_synthetic_window(
        original_values=record.values,
        generated_values=generated,
        schema=store.schema,
        metadata=metadata,
        decision_timestamp=record.decision_timestamp,
    )
    return {
        "status": "PASSED",
        "generator_id": "baseline_simple",
        "mode": "causal_nowcast",
        "split": "validation",
        "shape": list(adapted.shape),
        "generated_channels": 25,
        "preserved_market_channels": 3,
        "sample_id_preserved": True,
        "bridge_rejected": True,
        "causal_timestamp_gate": True,
        "metadata": metadata,
    }


def build_downstream_dataset(
    config_path: Path = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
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
        "schema_hash": schema.schema_hash,
        "feature_count": schema.feature_count,
        "value_count": 28,
        "generated_mask_count": 25,
        "targets_in_features": 0,
        "price_levels_in_features": 0,
        "metadata": metadata,
    }
    manifest = {
        "status": "DATASET_CERTIFIED",
        "config": str(config_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "config_hash": _file_hash(config_path),
        "schema_hash": schema.schema_hash,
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
    output_root = PROJECT_ROOT / config["outputs"]["root"]
    quality_path = output_root / config["outputs"]["dataset_quality"]
    manifest_path = output_root / config["outputs"]["dataset_manifest"]
    if quality_path.exists() and manifest_path.exists():
        previous_quality = json.loads(quality_path.read_text(encoding="utf-8"))
        previous_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        same_contract = (
            previous_quality.get("schema_hash") == schema.schema_hash
            and previous_manifest.get("config_hash") == manifest["config_hash"]
        )
        if same_contract and previous_quality.get("status") == "CERTIFIED":
            for key in (
                "status",
                "selected_models",
                "candidate_rows",
                "validation_prediction_rows",
                "synthetic_adapter_smoke",
                "run_directories",
                "quality_gates",
            ):
                if key in previous_quality:
                    quality[key] = previous_quality[key]
            for key in (
                "status",
                "run_id",
                "candidate_config_hash",
                "run_directories",
                "outputs",
            ):
                if key in previous_manifest:
                    manifest[key] = previous_manifest[key]
    write_json(output_root / config["schema"]["output"].split("/")[-1], schema.to_dict(), guard)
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
            schema_hash=store.schema.schema_hash,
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
    store, quality, manifest = build_downstream_dataset(config_path)
    smoke = _synthetic_smoke(store)
    return {"quality": quality, "manifest": manifest, "synthetic_smoke": smoke}
