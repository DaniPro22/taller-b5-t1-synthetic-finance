"""Real-only train/validation selection with a sealed test boundary."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from synthfinance.downstream.contracts import DownstreamContractError, TargetTransform
from synthfinance.downstream.dataset import DownstreamWindowStore
from synthfinance.downstream.evaluation import equal_ticker_metrics
from synthfinance.downstream.features import SummaryScaler, static_one_hot, summarize_window
from synthfinance.downstream.models import (
    NumpyRidgeRegressor,
    TrainMeanRegressor,
    build_causal_tcn,
    configure_torch_determinism,
    derive_downstream_seed,
)


@dataclass(frozen=True)
class PreparedSummaries:
    values: np.ndarray
    targets_volatility: np.ndarray
    targets_return: np.ndarray
    tickers: np.ndarray
    sectors: np.ndarray
    splits: np.ndarray
    window_ids: np.ndarray
    feature_names: tuple[str, ...]


@dataclass(frozen=True)
class SelectionResult:
    task: str
    selected_candidate: str
    table: pd.DataFrame
    validation_predictions: pd.DataFrame
    target_transform: TargetTransform
    summary_scaler: SummaryScaler


def prepare_summaries(
    store: DownstreamWindowStore,
    *,
    tickers: Sequence[str],
    sectors: Sequence[str],
) -> PreparedSummaries:
    rows: list[np.ndarray] = []
    vol: list[float] = []
    ret: list[float] = []
    row_tickers: list[str] = []
    row_sectors: list[str] = []
    splits: list[str] = []
    window_ids: list[str] = []
    summary_names: list[str] | None = None
    for index in range(len(store)):
        record = store.get(index)
        summary, names = summarize_window(record.values, store.schema)
        static = static_one_hot(record.ticker, record.sector, tickers=tickers, sectors=sectors)
        rows.append(np.concatenate([summary, static]))
        vol.append(record.label_volatility)
        ret.append(record.label_return)
        row_tickers.append(record.ticker)
        row_sectors.append(record.sector)
        splits.append(record.split)
        window_ids.append(record.window_id)
        if summary_names is None:
            summary_names = [
                *names,
                *(f"ticker::{item}" for item in tickers),
                *(f"sector::{item}" for item in sectors),
            ]
    if summary_names is None:
        raise DownstreamContractError("no downstream windows were materialized")
    return PreparedSummaries(
        values=np.stack(rows),
        targets_volatility=np.asarray(vol, dtype=np.float64),
        targets_return=np.asarray(ret, dtype=np.float64),
        tickers=np.asarray(row_tickers, dtype=str),
        sectors=np.asarray(row_sectors, dtype=str),
        splits=np.asarray(splits, dtype=str),
        window_ids=np.asarray(window_ids, dtype=str),
        feature_names=tuple(summary_names),
    )


def candidate_specs(config: dict[str, Any]) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = [{"family": "train_mean", "candidate_id": "train_mean"}]
    for alpha in config["ridge_summary"]["alpha"]:
        specs.append(
            {
                "family": "ridge_summary",
                "candidate_id": f"ridge_summary_alpha_{float(alpha):g}",
                "alpha": float(alpha),
            }
        )
    tcn = config["causal_tcn_small"]
    for channels in tcn["channels"]:
        for learning_rate in tcn["learning_rate"]:
            specs.append(
                {
                    "family": "causal_tcn_small",
                    "candidate_id": f"causal_tcn_small_c{channels}_lr{float(learning_rate):g}",
                    "channels": int(channels),
                    "learning_rate": float(learning_rate),
                }
            )
    return specs


def _primary_metric(task: str, metrics: dict[str, float]) -> float:
    return metrics["rmse_log"] if task == "volatility" else metrics["mae_raw"]


def within_ticker_permutation(
    indices: np.ndarray, store: DownstreamWindowStore, *, seed: int
) -> np.ndarray:
    """Create a deterministic donor permutation without crossing ticker or split."""

    selected = np.asarray(indices, dtype=np.int64)
    records = [store.get(int(index)) for index in selected]
    if any(record.split != "validation" for record in records):
        raise DownstreamContractError("feature sensitivity is validation-only")
    tickers = np.asarray([record.ticker for record in records], dtype=str)
    donors = selected.copy()
    rng = np.random.default_rng(seed)
    for ticker in sorted(set(tickers)):
        positions = np.flatnonzero(tickers == ticker)
        order = rng.permutation(len(positions))
        if len(positions) > 1 and np.array_equal(order, np.arange(len(positions))):
            order = np.roll(order, 1)
        donors[positions] = selected[positions[order]]
        if any(store.get(int(index)).ticker != ticker for index in donors[positions]):
            raise DownstreamContractError("feature permutation crossed a ticker boundary")
    return donors


def train_tcn_candidate(
    *,
    store: DownstreamWindowStore,
    train_indices: np.ndarray,
    validation_indices: np.ndarray,
    task: str,
    target_transform: TargetTransform,
    tickers: Sequence[str],
    sectors: Sequence[str],
    spec: dict[str, Any],
    tcn_config: dict[str, Any],
    seed: int,
    sensitivity_blocks: Mapping[str, Sequence[int]] | None = None,
) -> tuple[
    np.ndarray,
    int,
    list[dict[str, float]],
    dict[str, float | bool],
    dict[str, np.ndarray],
]:
    torch = configure_torch_determinism(seed)
    static_width = len(tickers) + len(sectors)
    model = build_causal_tcn(
        input_features=store.schema.feature_count,
        static_features=static_width,
        channels=spec["channels"],
        dropout=float(tcn_config["dropout"]),
    )
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=spec["learning_rate"],
        weight_decay=float(tcn_config["weight_decay"]),
    )
    loss_fn = torch.nn.HuberLoss(delta=float(tcn_config["huber_delta"]))
    rng = np.random.default_rng(seed)
    batch_size = int(tcn_config["batch_size"])
    best_state: dict[str, Any] | None = None
    best_loss = math.inf
    best_epoch = 0
    wait = 0
    history: list[dict[str, float]] = []
    first_grad_norm: float | None = None
    last_grad_norm = 0.0

    def batch(
        indices: np.ndarray,
        *,
        donor_indices: np.ndarray | None = None,
        replace_columns: Sequence[int] = (),
    ) -> tuple[Any, Any, Any]:
        records = [store.get(int(item)) for item in indices]
        dynamic_values = np.stack([item.values for item in records])
        if donor_indices is not None:
            donor_values = np.stack([store.get(int(item)).values for item in donor_indices])
            dynamic_values[:, :, list(replace_columns)] = donor_values[:, :, list(replace_columns)]
        dynamic = torch.from_numpy(dynamic_values)
        static = torch.from_numpy(
            np.stack(
                [
                    static_one_hot(item.ticker, item.sector, tickers=tickers, sectors=sectors)
                    for item in records
                ]
            ).astype(np.float32)
        )
        raw = np.asarray(
            [
                item.label_volatility if task == "volatility" else item.label_return
                for item in records
            ]
        )
        target = torch.from_numpy(target_transform.forward(raw).astype(np.float32))
        return dynamic, static, target

    for epoch in range(int(tcn_config["max_epochs"])):
        model.train()
        shuffled = rng.permutation(train_indices)
        train_losses: list[float] = []
        epoch_grad_norms: list[float] = []
        for start in range(0, len(shuffled), batch_size):
            dynamic, static, target = batch(shuffled[start : start + batch_size])
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(dynamic, static), target)
            loss.backward()
            grad_norm = float(
                np.sqrt(
                    sum(
                        float(torch.sum(parameter.grad.detach() ** 2))
                        for parameter in model.parameters()
                        if parameter.grad is not None
                    )
                )
            )
            optimizer.step()
            train_losses.append(float(loss.detach()))
            epoch_grad_norms.append(grad_norm)
        model.eval()
        validation_losses: list[float] = []
        with torch.no_grad():
            for start in range(0, len(validation_indices), batch_size):
                dynamic, static, target = batch(validation_indices[start : start + batch_size])
                validation_losses.append(float(loss_fn(model(dynamic, static), target)))
        validation_loss = float(np.mean(validation_losses))
        history.append(
            {
                "epoch": float(epoch + 1),
                "train_loss": float(np.mean(train_losses)),
                "validation_loss": validation_loss,
                "grad_norm": float(np.mean(epoch_grad_norms)),
            }
        )
        if first_grad_norm is None:
            first_grad_norm = float(np.mean(epoch_grad_norms))
        last_grad_norm = float(np.mean(epoch_grad_norms))
        if validation_loss < best_loss - float(tcn_config["min_delta"]):
            best_loss = validation_loss
            best_epoch = epoch + 1
            best_state = {key: value.detach().clone() for key, value in model.state_dict().items()}
            wait = 0
        else:
            wait += 1
        if wait >= int(tcn_config["early_stopping_patience"]):
            break
    if best_state is None:
        raise DownstreamContractError("TCN failed to produce a validation checkpoint")
    model.load_state_dict(best_state)
    model.eval()
    checkpoint_restored = all(
        torch.equal(model.state_dict()[key], value) for key, value in best_state.items()
    )

    def predict(
        indices: np.ndarray,
        *,
        donor_indices: np.ndarray | None = None,
        replace_columns: Sequence[int] = (),
    ) -> np.ndarray:
        predictions: list[np.ndarray] = []
        with torch.no_grad():
            for start in range(0, len(indices), batch_size):
                stop = start + batch_size
                dynamic, static, _ = batch(
                    indices[start:stop],
                    donor_indices=None if donor_indices is None else donor_indices[start:stop],
                    replace_columns=replace_columns,
                )
                predictions.append(model(dynamic, static).numpy())
        return np.concatenate(predictions)

    validation_predictions = predict(validation_indices)
    sensitivity_predictions: dict[str, np.ndarray] = {}
    if sensitivity_blocks:
        donor_indices = within_ticker_permutation(validation_indices, store, seed=seed)
        for name, columns in sensitivity_blocks.items():
            sensitivity_predictions[name] = predict(
                validation_indices,
                donor_indices=donor_indices,
                replace_columns=columns,
            )
    parameter_count = sum(parameter.numel() for parameter in model.parameters())
    diagnostics = {
        "initial_train_loss": history[0]["train_loss"],
        "final_train_loss": history[-1]["train_loss"],
        "best_validation_loss": best_loss,
        "best_epoch": float(best_epoch),
        "initial_grad_norm": float(first_grad_norm or 0.0),
        "final_grad_norm": last_grad_norm,
        "checkpoint_restored": checkpoint_restored,
    }
    return (
        validation_predictions,
        int(parameter_count),
        history,
        diagnostics,
        sensitivity_predictions,
    )


def select_task(
    *,
    task: str,
    store: DownstreamWindowStore,
    summaries: PreparedSummaries,
    candidate_config: dict[str, Any],
    tickers: Sequence[str],
    sectors: Sequence[str],
    base_seed: int,
    run_id: str,
) -> SelectionResult:
    train_mask = summaries.splits == "train"
    validation_mask = summaries.splits == "validation"
    if not train_mask.any() or not validation_mask.any() or (summaries.splits == "test").any():
        raise DownstreamContractError("selection requires train+validation and forbids test")
    target_raw = summaries.targets_volatility if task == "volatility" else summaries.targets_return
    target_transform = TargetTransform.fit(
        task, target_raw[train_mask], summaries.splits[train_mask]
    )
    static_width = len(tickers) + len(sectors)
    dynamic_names = summaries.feature_names[:-static_width]
    summary_scaler = SummaryScaler.fit(
        summaries.values[train_mask, :-static_width], dynamic_names, summaries.splits[train_mask]
    )
    scaled_dynamic = summary_scaler.transform(summaries.values[:, :-static_width])
    x = np.concatenate([scaled_dynamic, summaries.values[:, -static_width:]], axis=1)
    y = target_transform.forward(target_raw)
    validation_tickers = summaries.tickers[validation_mask]
    table_rows: list[dict[str, object]] = []
    prediction_rows: list[dict[str, object]] = []
    train_indices = store.subset_indices("train")
    validation_indices = store.subset_indices("validation")
    for spec in candidate_specs(candidate_config):
        for repetition in range(int(candidate_config["repetitions"])):
            seed = derive_downstream_seed(
                base_seed,
                task=task,
                candidate_id=spec["candidate_id"],
                repetition=repetition,
                split="train_validation",
                run_id=run_id,
            )
            history: list[dict[str, float]] = []
            diagnostics: dict[str, object] = {}
            standardized_train: np.ndarray | None = None
            if spec["family"] == "train_mean":
                model = TrainMeanRegressor().fit(y[train_mask], splits=summaries.splits[train_mask])
                standardized_train = model.predict(int(train_mask.sum()))
                standardized = model.predict(int(validation_mask.sum()))
                parameter_count = model.parameter_count
                diagnostics = {"intercept": float(model.mean_), "coefficient_norm": 0.0}
            elif spec["family"] == "ridge_summary":
                model = NumpyRidgeRegressor(alpha=spec["alpha"]).fit(
                    x[train_mask], y[train_mask], splits=summaries.splits[train_mask]
                )
                standardized_train = model.predict(x[train_mask])
                standardized = model.predict(x[validation_mask])
                parameter_count = model.parameter_count
                centered = x[train_mask] - np.mean(x[train_mask], axis=0)
                gram = centered.T @ centered
                gram.flat[:: gram.shape[0] + 1] += float(spec["alpha"])
                eigenvalues = np.linalg.eigvalsh(gram)
                diagnostics = {
                    "intercept": float(model.intercept_),
                    "coefficient_norm": float(np.linalg.norm(model.coefficients_)),
                    "condition_number": float(eigenvalues[-1] / eigenvalues[0]),
                    "constant_summary_features": int(
                        np.sum(np.std(x[train_mask], axis=0, ddof=0) == 0)
                    ),
                    "nonfinite_summary_values": int(np.size(x) - np.isfinite(x).sum()),
                    "max_abs_summary_value": float(np.max(np.abs(x))),
                }
            else:
                (
                    standardized,
                    parameter_count,
                    history,
                    diagnostics,
                    _,
                ) = train_tcn_candidate(
                    store=store,
                    train_indices=train_indices,
                    validation_indices=validation_indices,
                    task=task,
                    target_transform=target_transform,
                    tickers=tickers,
                    sectors=sectors,
                    spec=spec,
                    tcn_config=candidate_config["causal_tcn_small"],
                    seed=seed,
                )
            predicted_raw = target_transform.inverse(standardized)
            train_metrics = (
                equal_ticker_metrics(
                    task=task,
                    actual_raw=target_raw[train_mask],
                    predicted_raw=target_transform.inverse(standardized_train),
                    tickers=summaries.tickers[train_mask],
                    split="train",
                )
                if standardized_train is not None
                else {}
            )
            metrics = equal_ticker_metrics(
                task=task,
                actual_raw=target_raw[validation_mask],
                predicted_raw=predicted_raw,
                tickers=validation_tickers,
            )
            validation_percentiles = np.quantile(predicted_raw, [0.01, 0.5, 0.99])
            table_rows.append(
                {
                    "task": task,
                    "candidate_id": spec["candidate_id"],
                    "family": spec["family"],
                    "repetition": repetition,
                    "seed": seed,
                    "parameter_count": parameter_count,
                    "primary_metric": _primary_metric(task, metrics),
                    **metrics,
                    **{f"train_{key}": value for key, value in train_metrics.items()},
                    **{f"validation_{key}": value for key, value in metrics.items()},
                    "validation_prediction_mean": float(np.mean(predicted_raw)),
                    "validation_prediction_std": float(np.std(predicted_raw, ddof=0)),
                    "validation_prediction_min": float(np.min(predicted_raw)),
                    "validation_prediction_p01": float(validation_percentiles[0]),
                    "validation_prediction_p50": float(validation_percentiles[1]),
                    "validation_prediction_p99": float(validation_percentiles[2]),
                    "validation_prediction_max": float(np.max(predicted_raw)),
                    "validation_prediction_nonfinite": int(
                        np.size(predicted_raw) - np.isfinite(predicted_raw).sum()
                    ),
                    **diagnostics,
                    "epochs_completed": len(history),
                    "test_status": "sealed_not_evaluated",
                }
            )
            for window_id, ticker, actual_value, predicted_value in zip(
                summaries.window_ids[validation_mask],
                validation_tickers,
                target_raw[validation_mask],
                predicted_raw,
                strict=True,
            ):
                prediction_rows.append(
                    {
                        "task": task,
                        "candidate_id": spec["candidate_id"],
                        "repetition": repetition,
                        "window_id": window_id,
                        "ticker": ticker,
                        "split": "validation",
                        "actual": actual_value,
                        "prediction": predicted_value,
                    }
                )
    table = pd.DataFrame(table_rows)
    aggregate = (
        table.groupby(["candidate_id", "family"], as_index=False)
        .agg(
            primary_mean=("primary_metric", "mean"),
            primary_std=("primary_metric", "std"),
            parameter_count=("parameter_count", "max"),
        )
        .sort_values("primary_mean")
    )
    best = float(aggregate["primary_mean"].min())
    threshold = best * (1.0 + float(candidate_config["practical_tie_relative"]))
    selected = (
        aggregate[aggregate["primary_mean"] <= threshold]
        .sort_values(["parameter_count", "primary_std", "candidate_id"])
        .iloc[0]
    )
    selected_id = str(selected["candidate_id"])
    predictions = pd.DataFrame(prediction_rows)
    predictions = predictions[predictions["candidate_id"] == selected_id].reset_index(drop=True)
    return SelectionResult(
        task=task,
        selected_candidate=selected_id,
        table=table,
        validation_predictions=predictions,
        target_transform=target_transform,
        summary_scaler=summary_scaler,
    )
