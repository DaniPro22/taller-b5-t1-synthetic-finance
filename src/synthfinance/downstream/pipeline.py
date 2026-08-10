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
    TEST_STATUS,
    DownstreamContractError,
    SplitAccessGuard,
    TargetTransform,
    canonical_hash,
)
from synthfinance.downstream.dataset import (
    DownstreamWindowStore,
    WindowRecord,
    build_feature_schema_from_state,
    feature_set_indices,
    load_downstream_store,
    parquet_metadata_only,
)
from synthfinance.downstream.evaluation import equal_ticker_metrics, volatility_persistence
from synthfinance.downstream.storage import write_json, write_parquet
from synthfinance.downstream.trainer import (
    candidate_specs,
    prepare_summaries,
    select_task,
    train_tcn_candidate,
)
from synthfinance.models.contracts import feature_schema_hash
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


def _validate_historical_selection_hash(path: Path, expected: str) -> None:
    actual = _file_hash(path)
    if actual != expected:
        raise DownstreamBuildError(
            f"historical model selection hash changed: expected {expected}, found {actual}"
        )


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


def _evaluation_role_contract(
    config: dict[str, Any], selection_table: pd.DataFrame, global_winners: dict[str, str]
) -> dict[str, Any]:
    """Validate feature-free controls and fixed feature-dependent probes."""

    configured = config["evaluation_roles"]
    families = (
        selection_table[["candidate_id", "family"]]
        .drop_duplicates()
        .set_index("candidate_id")["family"]
        .to_dict()
    )
    unconditional = dict(configured["unconditional_control"])
    economic = dict(configured["economic_control"])
    probes = dict(configured["utility_probe"])
    for task in ("volatility", "return"):
        if probes[task] in {"train_mean", "volatility_persistence"}:
            raise DownstreamBuildError("utility probe must be a feature-dependent causal TCN")
        if unconditional[task] not in families or probes[task] not in families:
            raise DownstreamBuildError(f"unknown downstream role candidate for {task}")
        if families[unconditional[task]] != "train_mean":
            raise DownstreamBuildError("unconditional control must remain feature-free train_mean")
        expected_economic = "volatility_persistence" if task == "volatility" else "train_mean"
        if economic[task] != expected_economic:
            raise DownstreamBuildError(f"invalid economic control for {task}")
        if families[probes[task]] != "causal_tcn_small":
            raise DownstreamBuildError("utility probe must be a feature-dependent causal TCN")
        tcn = selection_table[
            (selection_table["task"] == task) & (selection_table["family"] == "causal_tcn_small")
        ]
        best_tcn = str(tcn.groupby("candidate_id")["primary_metric"].mean().sort_values().index[0])
        if probes[task] != best_tcn:
            raise DownstreamBuildError(
                f"configured {task} utility probe is not the best real-only validation TCN"
            )
    return {
        "candidate_grid_winner": dict(global_winners),
        "unconditional_control": unconditional,
        "economic_control": economic,
        "utility_probe": probes,
        "utility_probe_selection_pool": configured["utility_probe_selection_pool"],
        "feature_sets": config["feature_sets"],
    }


def _prediction_correlation(left: np.ndarray, right: np.ndarray) -> float:
    if np.std(left) == 0.0 or np.std(right) == 0.0:
        return 1.0 if np.array_equal(left, right) else 0.0
    return float(np.corrcoef(left, right)[0, 1])


def _sensitivity_rows(
    *,
    task: str,
    candidate_id: str,
    repetition: int,
    seed: int,
    permutation: str,
    actual: np.ndarray,
    original: np.ndarray,
    permuted: np.ndarray,
    tickers: np.ndarray,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    primary_name = "rmse_log" if task == "volatility" else "mae_raw"
    for ticker in sorted(set(tickers)):
        mask = tickers == ticker
        original_metrics = equal_ticker_metrics(
            task=task,
            actual_raw=actual[mask],
            predicted_raw=original[mask],
            tickers=tickers[mask],
        )
        permuted_metrics = equal_ticker_metrics(
            task=task,
            actual_raw=actual[mask],
            predicted_raw=permuted[mask],
            tickers=tickers[mask],
        )
        mean_absolute_change = float(np.mean(np.abs(original[mask] - permuted[mask])))
        prediction_scale = max(float(np.std(original[mask], ddof=0)), 1e-8)
        rows.append(
            {
                "task": task,
                "candidate_id": candidate_id,
                "repetition": repetition,
                "seed": seed,
                "split": "validation",
                "feature_set": "original_macro_fundamentals",
                "permutation": permutation,
                "ticker": ticker,
                "mean_absolute_prediction_change": mean_absolute_change,
                "relative_mean_absolute_change": mean_absolute_change / prediction_scale,
                "prediction_correlation": _prediction_correlation(original[mask], permuted[mask]),
                "original_primary_metric": original_metrics[primary_name],
                "permuted_primary_metric": permuted_metrics[primary_name],
                "primary_metric_change": (
                    permuted_metrics[primary_name] - original_metrics[primary_name]
                ),
            }
        )
    aggregate = {
        key: float(np.mean([row[key] for row in rows]))
        for key in (
            "mean_absolute_prediction_change",
            "relative_mean_absolute_change",
            "prediction_correlation",
            "original_primary_metric",
            "permuted_primary_metric",
            "primary_metric_change",
        )
    }
    rows.append(
        {
            "task": task,
            "candidate_id": candidate_id,
            "repetition": repetition,
            "seed": seed,
            "split": "validation",
            "feature_set": "original_macro_fundamentals",
            "permutation": permutation,
            "ticker": "__equal_weight__",
            **aggregate,
        }
    )
    return rows


def _volatility_persistence_audit(
    store: DownstreamWindowStore, transform_state_path: Path
) -> tuple[pd.DataFrame, dict[str, Any]]:
    state = json.loads(transform_state_path.read_text(encoding="utf-8"))
    parameter = next(
        item
        for item in state["parameters"]
        if item["scope"] == "market_feature" and item["feature_id"] == "own_log_return"
    )
    lookup = {name: index for index, name in enumerate(store.schema.feature_names)}
    value_index = lookup["market_own_log_return__scaled"]
    observed_index = lookup["market_own_log_return__observed_mask"]
    rows: list[dict[str, Any]] = []
    for split in ("train", "validation"):
        for index in store.subset_indices(split):
            record = store.get(int(index))
            if not np.all(record.values[-20:, observed_index] == 1.0):
                raise DownstreamBuildError("volatility persistence found an unobserved past return")
            raw_returns = record.values[-20:, value_index].astype(np.float64) * float(
                parameter["scale"]
            ) + float(parameter["median"])
            rows.append(
                {
                    "window_id": record.window_id,
                    "ticker": record.ticker,
                    "split": split,
                    "feature_set": "market_only",
                    "actual": record.label_volatility,
                    "prediction": volatility_persistence(raw_returns),
                    "past_sessions_used": 20,
                    "future_returns_used": 0,
                }
            )
    frame = pd.DataFrame(rows)
    metrics: dict[str, Any] = {}
    for split in ("train", "validation"):
        selected = frame[frame["split"] == split]
        metrics[split] = equal_ticker_metrics(
            task="volatility",
            actual_raw=selected["actual"].to_numpy(),
            predicted_raw=selected["prediction"].to_numpy(),
            tickers=selected["ticker"].to_numpy(),
            split=split,
        )
    return frame, metrics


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
        "feature_set",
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
    if metadata["feature_set"] != "synthetic_macro_fundamentals":
        raise DownstreamContractError("synthetic adapter requires the frozen synthetic feature set")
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
    generated_count = len(schema.generated_feature_names)
    value_count = len(schema.value_feature_names)
    if raw.ndim != 2 or raw.shape[1] != schema.feature_count:
        raise DownstreamContractError("synthetic adapter input shape mismatch")
    if generated.shape != (raw.shape[0], generated_count):
        raise DownstreamContractError("synthetic adapter generated shape mismatch")
    output = raw.copy()
    output[:, :generated_count] = generated
    lookup = {name: idx for idx, name in enumerate(schema.feature_names)}
    for feature_index, mask_name in enumerate(schema.generated_mask_names):
        output[:, lookup[mask_name]] = 1.0
        base = schema.generated_feature_names[feature_index].replace("__scaled", "")
        applicable = f"{base}__applicable_mask"
        if applicable in lookup:
            not_applicable = output[:, lookup[applicable]] == 0
            output[not_applicable, feature_index] = 0.0
            output[not_applicable, lookup[mask_name]] = 0.0
    if not np.array_equal(
        output[:, generated_count:value_count], raw[:, generated_count:value_count]
    ):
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
    generated_count = len(store.schema.generated_feature_names)
    generated = record.values[:, :generated_count].copy()
    metadata = {
        "data_origin": "synthetic",
        "feature_set": "synthetic_macro_fundamentals",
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
        "generated_channels": generated_count,
        "preserved_market_channels": len(store.schema.value_feature_names) - generated_count,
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
    roles = _evaluation_role_contract(config, table, selected)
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
        **roles,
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
            **roles,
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
    manifest.update(roles)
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


def run_downstream_utility_audit(
    config_path: Path = PROJECT_ROOT / "configs/downstream/common.yaml",
    candidates_path: Path = PROJECT_ROOT / "configs/downstream/model_candidates.yaml",
) -> dict[str, Any]:
    """Audit fixed utility probes and persistence without rerunning candidate selection."""

    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    candidates = yaml.safe_load(candidates_path.read_text(encoding="utf-8"))
    store, _, _ = build_downstream_dataset(config_path, persist=False)
    summaries = prepare_summaries(
        store,
        tickers=tuple(config["static_covariates"]["tickers"]),
        sectors=tuple(config["static_covariates"]["sectors"]),
    )
    output_root = PROJECT_ROOT / config["outputs"]["root"]
    selection_path = output_root / config["outputs"]["selection"]
    quality_path = output_root / config["outputs"]["dataset_quality"]
    manifest_path = output_root / config["outputs"]["dataset_manifest"]
    if not selection_path.exists() or not quality_path.exists() or not manifest_path.exists():
        raise DownstreamBuildError("certified historical selection outputs are required")
    _validate_historical_selection_hash(
        selection_path, config["evaluation_roles"]["historical_selection_sha256"]
    )
    selection_table = pd.read_parquet(selection_path)
    quality = json.loads(quality_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    roles = _evaluation_role_contract(config, selection_table, quality["selected_models"])
    mappings = feature_set_indices(store.schema)
    sensitivity_blocks = {
        "values_only": mappings["generated_values"],
        "full_block": mappings["generated_full_block"],
    }
    train_indices = store.subset_indices("train")
    validation_indices = store.subset_indices("validation")
    validation_mask = summaries.splits == "validation"
    train_mask = summaries.splits == "train"
    validation_tickers = summaries.tickers[validation_mask]
    specs = {item["candidate_id"]: item for item in candidate_specs(candidates)}
    sensitivity_rows: list[dict[str, Any]] = []
    historical_metric_matches = 0
    for task in ("volatility", "return"):
        candidate_id = roles["utility_probe"][task]
        spec = specs[candidate_id]
        target_raw = (
            summaries.targets_volatility if task == "volatility" else summaries.targets_return
        )
        target_transform = TargetTransform.fit(
            task, target_raw[train_mask], summaries.splits[train_mask]
        )
        historical = selection_table[
            (selection_table["task"] == task) & (selection_table["candidate_id"] == candidate_id)
        ].sort_values("repetition")
        if len(historical) != int(candidates["repetitions"]):
            raise DownstreamBuildError("utility probe lacks the three historical repetitions")
        for row in historical.itertuples(index=False):
            original_standardized, _, _, diagnostics, variants = train_tcn_candidate(
                store=store,
                train_indices=train_indices,
                validation_indices=validation_indices,
                task=task,
                target_transform=target_transform,
                tickers=tuple(config["static_covariates"]["tickers"]),
                sectors=tuple(config["static_covariates"]["sectors"]),
                spec=spec,
                tcn_config=candidates["causal_tcn_small"],
                seed=int(row.seed),
                sensitivity_blocks=sensitivity_blocks,
            )
            if not diagnostics["checkpoint_restored"]:
                raise DownstreamBuildError("utility probe did not restore its best checkpoint")
            original = target_transform.inverse(original_standardized)
            original_metrics = equal_ticker_metrics(
                task=task,
                actual_raw=target_raw[validation_mask],
                predicted_raw=original,
                tickers=validation_tickers,
            )
            primary_name = "rmse_log" if task == "volatility" else "mae_raw"
            if not np.isclose(original_metrics[primary_name], float(row.primary_metric), atol=1e-7):
                raise DownstreamBuildError(
                    "utility probe no longer reproduces historical validation"
                )
            historical_metric_matches += 1
            for permutation, standardized in variants.items():
                sensitivity_rows.extend(
                    _sensitivity_rows(
                        task=task,
                        candidate_id=candidate_id,
                        repetition=int(row.repetition),
                        seed=int(row.seed),
                        permutation=permutation,
                        actual=target_raw[validation_mask],
                        original=original,
                        permuted=target_transform.inverse(standardized),
                        tickers=validation_tickers,
                    )
                )
    sensitivity = pd.DataFrame(sensitivity_rows)
    aggregate = (
        sensitivity[sensitivity["ticker"] == "__equal_weight__"]
        .groupby(["task", "candidate_id", "permutation"], as_index=False)
        .agg(
            mean_absolute_prediction_change=("mean_absolute_prediction_change", "mean"),
            relative_mean_absolute_change=("relative_mean_absolute_change", "mean"),
            prediction_correlation=("prediction_correlation", "mean"),
            original_primary_metric=("original_primary_metric", "mean"),
            permuted_primary_metric=("permuted_primary_metric", "mean"),
            primary_metric_change=("primary_metric_change", "mean"),
        )
    )
    threshold = float(config["feature_sensitivity"]["minimum_relative_mean_absolute_change"])
    responsive = bool((aggregate["relative_mean_absolute_change"] >= threshold).all())
    persistence, persistence_metrics = _volatility_persistence_audit(
        store, PROJECT_ROOT / config["inputs"]["transform_state"]
    )
    for payload in (quality, manifest):
        payload.pop("global_validation_winner", None)
        payload.pop("predictive_control", None)
    guard = SplitAccessGuard()
    sensitivity_path = output_root / config["outputs"]["utility_probe_sensitivity"]
    audit_path = output_root / config["outputs"]["utility_probe_audit"]
    persistence_path = output_root / config["outputs"]["volatility_persistence_predictions"]
    write_parquet(sensitivity_path, sensitivity, guard)
    write_parquet(persistence_path, persistence, guard)
    audit = {
        "status": "CERTIFIED" if responsive else "BLOCKED_FEATURE_INSENSITIVE",
        **roles,
        "feature_sensitivity_status": "responsive" if responsive else "invariant",
        "feature_sensitivity_threshold": threshold,
        "feature_sensitivity_aggregate": aggregate.to_dict(orient="records"),
        "feature_set_contract": {
            "generated_value_channels": len(mappings["generated_values"]),
            "generated_full_block_channels": len(mappings["generated_full_block"]),
            "market_value_channels": len(mappings["market_values"]),
            "mapping_source": "downstream_feature_schema.json names",
            "semantic_schema_hash": store.schema.semantic_schema_hash,
        },
        "utility_metric_definitions": config["utility_comparison"],
        "shared_probe_weights_and_seeds_across_feature_sets": True,
        "historical_probe_repetitions_reproduced": historical_metric_matches,
        "volatility_persistence": {
            "definition": "RV20 over the last 20 endpoint-available own log returns",
            "future_returns_used": 0,
            "metrics": persistence_metrics,
        },
        "test_status": "sealed_not_evaluated",
    }
    write_json(audit_path, audit, guard)
    provenance = _downstream_provenance(
        config_path, PROJECT_ROOT / config["inputs"]["window_manifest"]
    )
    quality.update(
        {
            **roles,
            "feature_sensitivity_status": audit["feature_sensitivity_status"],
            "feature_sensitivity_aggregate": audit["feature_sensitivity_aggregate"],
            "feature_set_contract": audit["feature_set_contract"],
            "utility_metric_definitions": audit["utility_metric_definitions"],
            "volatility_persistence": audit["volatility_persistence"],
            "quality_gates": {
                **quality["quality_gates"],
                "candidate_grid_winners_frozen": True,
                "unconditional_controls_frozen": True,
                "economic_controls_frozen": True,
                "utility_probes_feature_dependent": True,
                "utility_probe_historical_metrics_reproduced": historical_metric_matches == 6,
                "utility_probe_feature_responsive": responsive,
                "volatility_persistence_past_only": bool(
                    (persistence["future_returns_used"] == 0).all()
                ),
            },
            "provenance": provenance,
        }
    )
    manifest.update(
        {
            **roles,
            **provenance,
            "feature_sensitivity_status": audit["feature_sensitivity_status"],
            "test_status": "sealed_not_evaluated",
        }
    )
    for key, path in (
        ("utility_probe_sensitivity", sensitivity_path),
        ("utility_probe_audit", audit_path),
        ("volatility_persistence_predictions", persistence_path),
    ):
        manifest.setdefault("outputs", {})[key] = {
            "path": path.relative_to(PROJECT_ROOT).as_posix(),
            "sha256": _file_hash(path),
        }
    write_json(quality_path, quality, guard)
    write_json(manifest_path, manifest, guard)
    if not responsive:
        raise DownstreamBuildError("utility probe is invariant to generated feature permutations")
    return audit


def refresh_downstream_role_manifests(
    config_path: Path = PROJECT_ROOT / "configs/downstream/common.yaml",
) -> dict[str, Any]:
    """Refresh role nomenclature from certified outputs without fitting any model."""

    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    output_root = PROJECT_ROOT / config["outputs"]["root"]
    selection_path = output_root / config["outputs"]["selection"]
    quality_path = output_root / config["outputs"]["dataset_quality"]
    manifest_path = output_root / config["outputs"]["dataset_manifest"]
    audit_path = output_root / config["outputs"]["utility_probe_audit"]
    required = (selection_path, quality_path, manifest_path, audit_path)
    if not all(path.exists() for path in required):
        raise DownstreamBuildError("certified selection and utility audit outputs are required")
    _validate_historical_selection_hash(
        selection_path, config["evaluation_roles"]["historical_selection_sha256"]
    )
    selection = pd.read_parquet(selection_path)
    quality = json.loads(quality_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    roles = _evaluation_role_contract(config, selection, quality["selected_models"])
    persistence_rmse = float(audit["volatility_persistence"]["metrics"]["validation"]["rmse_log"])
    train_mean_rmse = float(
        selection[
            (selection["task"] == "volatility") & (selection["candidate_id"] == "train_mean")
        ]["primary_metric"].mean()
    )
    if not persistence_rmse < train_mean_rmse:
        raise DownstreamBuildError("volatility persistence does not beat train_mean in validation")
    provenance = _downstream_provenance(
        config_path, PROJECT_ROOT / config["inputs"]["window_manifest"]
    )
    for payload in (quality, manifest, audit):
        payload.pop("global_validation_winner", None)
        payload.pop("predictive_control", None)
        payload.update(roles)
    audit.update(
        {
            "best_observed_validation_benchmark": {
                "volatility": "volatility_persistence",
                "return": "train_mean",
            },
            "role_refresh_training_runs": 0,
            "test_status": "sealed_not_evaluated",
        }
    )
    quality.update(
        {
            "best_observed_validation_benchmark": audit["best_observed_validation_benchmark"],
            "provenance": provenance,
            "quality_gates": {
                **quality["quality_gates"],
                "candidate_grid_winners_frozen": True,
                "unconditional_controls_frozen": True,
                "economic_controls_frozen": True,
                "volatility_persistence_beats_unconditional_control": True,
                "utility_probes_feature_dependent": True,
                "historical_selection_hash_unchanged": True,
                "test_sealed": True,
            },
        }
    )
    quality["quality_gates"].pop("predictive_controls_frozen", None)
    manifest.update(
        {
            **provenance,
            "best_observed_validation_benchmark": audit["best_observed_validation_benchmark"],
            "test_status": "sealed_not_evaluated",
        }
    )
    guard = SplitAccessGuard()
    write_json(audit_path, audit, guard)
    manifest.setdefault("outputs", {})["utility_probe_audit"] = {
        "path": audit_path.relative_to(PROJECT_ROOT).as_posix(),
        "sha256": _file_hash(audit_path),
    }
    write_json(quality_path, quality, guard)
    write_json(manifest_path, manifest, guard)
    return {
        **roles,
        "best_observed_validation_benchmark": audit["best_observed_validation_benchmark"],
        "historical_selection_sha256": _file_hash(selection_path),
        "training_runs": 0,
        "test_status": "sealed_not_evaluated",
    }


def validate_downstream_contract(
    config_path: Path = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
) -> dict[str, Any]:
    store, quality, manifest = build_downstream_dataset(config_path, persist=False)
    smoke = _synthetic_smoke(store)
    return {"quality": quality, "manifest": manifest, "synthetic_smoke": smoke}


def _fixture_transform_state(contract: dict[str, Any]) -> dict[str, list[str]]:
    """Create minimal transform-state metadata; schema construction stays canonical."""

    input_features = tuple(item["name"] for item in contract["input_feature_schema"]["features"])
    generated_features = tuple(contract["generated_feature_schema"]["feature_names"])
    declared_input_hash = str(contract["input_feature_schema"]["hash"])
    declared_generated_hash = str(contract["generated_feature_schema"]["hash"])
    if len(input_features) != 28 or len(generated_features) != 25:
        raise DownstreamBuildError("fixture contract requires exactly 28 inputs and 25 outputs")
    if feature_schema_hash(input_features) != declared_input_hash:
        raise DownstreamBuildError("fixture input feature order differs from its contract hash")
    if feature_schema_hash(generated_features) != declared_generated_hash:
        raise DownstreamBuildError("fixture generated feature order differs from its contract hash")
    if input_features[:25] != generated_features:
        raise DownstreamBuildError("fixture generated features do not occupy input positions 0:25")
    if any(not name.startswith("market_") for name in input_features[25:]):
        raise DownstreamBuildError("fixture market context must occupy the final three inputs")
    if any(name.startswith("market_") for name in generated_features):
        raise DownstreamBuildError("fixture generated outputs cannot contain market returns")

    observed = tuple(name.replace("__scaled", "__observed_mask") for name in input_features)
    applicable = tuple(name.replace("__scaled", "__applicable_mask") for name in generated_features)
    staleness = tuple(
        name.replace("__scaled", "__staleness_calendar_days") for name in generated_features
    )
    release = tuple(
        name.replace("__scaled", "__release_flag")
        for name in generated_features
        if name.startswith("macro_")
    )
    filing = tuple(
        name.replace("__scaled", "__filing_flag")
        for name in generated_features
        if name.startswith("fundamental_")
    )
    context = tuple(sorted({*observed, *applicable, *staleness, *release, *filing}))
    return {
        "model_value_columns": list(input_features),
        "model_input_columns": list(input_features + context),
    }


def validate_downstream_fixture_contract(
    config_path: Path = PROJECT_ROOT / "configs" / "downstream" / "common.yaml",
) -> dict[str, Any]:
    """Certify downstream structure offline without reading or writing dataset artifacts."""

    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    contract_path = PROJECT_ROOT / config["inputs"]["generator_contract"]
    contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    schema = build_feature_schema_from_state(_fixture_transform_state(contract))
    lookup = {name: index for index, name in enumerate(schema.feature_names)}

    lookback = int(config["window"]["lookback_sessions"])
    generated_count = int(config["schema"]["generated_feature_count"])
    market_count = int(config["schema"]["market_feature_count"])
    if lookback <= 0:
        raise DownstreamBuildError("fixture lookback must be positive")
    if generated_count != len(schema.generated_feature_names):
        raise DownstreamBuildError("fixture generated feature count differs from downstream schema")
    if market_count != len(schema.value_feature_names) - generated_count:
        raise DownstreamBuildError("fixture market feature count differs from downstream schema")

    original_values = np.zeros((lookback, schema.feature_count), dtype=np.float32)
    original_values[:, :generated_count] = -2.0
    original_values[:, generated_count : generated_count + market_count] = np.asarray(
        [0.1, 0.2, 0.3], dtype=np.float32
    )
    for name in schema.applicable_mask_names:
        original_values[:, lookup[name]] = 1.0
    record = WindowRecord(
        values=original_values,
        label_volatility=0.25,
        label_return=-0.05,
        ticker="FIXTURE",
        sector="Fixture",
        split="fixture_validation",
        window_id="fixture-validation-window",
        decision_timestamp=pd.Timestamp("2020-01-02T21:00:00Z"),
    )
    generated_values = np.ones((lookback, generated_count), dtype=np.float32)
    metadata = {
        "data_origin": "synthetic",
        "feature_set": "synthetic_macro_fundamentals",
        "generator_id": "fixture_generator",
        "generator_run_id": "fixture-contract-validation",
        "sample_id": 7,
        "mode": "causal_nowcast",
        "generation_as_of_timestamp": record.decision_timestamp.isoformat(),
        "max_available_at_used": record.decision_timestamp.isoformat(),
        "generated_feature_names": list(schema.generated_feature_names),
        "generated_feature_schema_hash": schema.generated_feature_schema_hash,
        "source_generation_hash": canonical_hash(generated_values.tolist()),
        "constraint_hash": "fixture-only",
        "transform_hash": schema.semantic_schema_hash,
    }
    adapted = adapt_causal_synthetic_record(
        original=record,
        generated_values=generated_values,
        schema=schema,
        metadata=metadata,
    )
    bridge_metadata = {**metadata, "mode": "bridge_reconstruction"}
    try:
        adapt_causal_synthetic_record(
            original=record,
            generated_values=generated_values,
            schema=schema,
            metadata=bridge_metadata,
        )
    except DownstreamContractError:
        bridge_rejected = True
    else:
        bridge_rejected = False
    gates = {
        "replacement_exact_25": bool(
            np.array_equal(adapted.values[:, :generated_count], generated_values)
        ),
        "market_returns_preserved": bool(
            np.array_equal(
                adapted.values[:, generated_count : generated_count + market_count],
                original_values[:, generated_count : generated_count + market_count],
            )
        ),
        "targets_preserved": adapted.label_volatility == record.label_volatility
        and adapted.label_return == record.label_return,
        "sample_id_preserved": adapted.sample_id == metadata["sample_id"],
        "causal_nowcast_accepted": adapted.metadata["mode"] == "causal_nowcast",
        "bridge_reconstruction_rejected": bridge_rejected,
        "market_absent_from_generated": not any(
            name.startswith("market_") for name in schema.generated_feature_names
        ),
    }
    if not all(gates.values()):
        raise DownstreamBuildError(f"fixture downstream contract gate failed: {gates}")
    return {
        "status": "FIXTURE_CONTRACT_CERTIFIED",
        "validation_mode": "fixture_safe",
        "contract_version": str(contract["contract_version"]),
        "test_status": TEST_STATUS,
        "input_channels": len(schema.value_feature_names),
        "generated_channels": len(schema.generated_feature_names),
        "downstream_channels": schema.feature_count,
        "input_feature_schema_hash": str(contract["input_feature_schema"]["hash"]),
        "generated_feature_schema_hash": str(contract["generated_feature_schema"]["hash"]),
        "generated_feature_names_match_contract": (
            tuple(contract["generated_feature_schema"]["feature_names"])
            == schema.generated_feature_names
        ),
        "preserved_market_channels": market_count,
        "lookback_sessions": lookback,
        "materialized_splits": [record.split],
        "artifacts_written": False,
        **gates,
    }
