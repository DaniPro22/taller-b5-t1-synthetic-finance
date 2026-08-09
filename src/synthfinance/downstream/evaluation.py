"""Equal-ticker downstream validation metrics; test is rejected centrally."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from synthfinance.downstream.contracts import DownstreamContractError, SplitAccessGuard


def volatility_persistence(past_log_returns: np.ndarray, *, horizon_sessions: int = 20) -> float:
    """Annualized realized volatility from the last known returns at the endpoint."""

    returns = np.asarray(past_log_returns, dtype=np.float64)
    if returns.ndim != 1 or len(returns) < horizon_sessions:
        raise DownstreamContractError("volatility persistence needs 20 past sessions")
    trailing = returns[-horizon_sessions:]
    if not np.isfinite(trailing).all():
        raise DownstreamContractError("volatility persistence requires finite past returns")
    return float(np.sqrt((252.0 / horizon_sessions) * np.sum(trailing**2)))


def _spearman(actual: np.ndarray, predicted: np.ndarray) -> float:
    if len(actual) < 2:
        return 0.0
    left = pd.Series(actual).rank(method="average").to_numpy()
    right = pd.Series(predicted).rank(method="average").to_numpy()
    if np.std(left) == 0 or np.std(right) == 0:
        return 0.0
    return float(np.corrcoef(left, right)[0, 1])


def _r2(actual: np.ndarray, predicted: np.ndarray) -> float:
    denominator = float(np.sum((actual - np.mean(actual)) ** 2))
    scale = max(1.0, float(np.sum(actual**2)))
    return (
        0.0
        if denominator <= np.finfo(np.float64).eps * scale
        else 1.0 - float(np.sum((actual - predicted) ** 2)) / denominator
    )


def equal_ticker_metrics(
    *,
    task: str,
    actual_raw: np.ndarray,
    predicted_raw: np.ndarray,
    tickers: Sequence[str],
    split: str = "validation",
    guard: SplitAccessGuard | None = None,
) -> dict[str, float]:
    guard = guard or SplitAccessGuard()
    guard.validate_requested([split], operation="metric evaluation")
    rows: list[dict[str, float]] = []
    tickers_array = np.asarray(tickers, dtype=str)
    actual = np.asarray(actual_raw, dtype=np.float64)
    predicted = np.asarray(predicted_raw, dtype=np.float64)
    if actual.shape != predicted.shape or actual.shape != tickers_array.shape:
        raise DownstreamContractError("metric arrays and tickers must have identical shape")
    if actual.size == 0 or not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise DownstreamContractError("metrics require finite, non-empty arrays")
    for ticker in sorted(set(tickers_array)):
        mask = tickers_array == ticker
        y = actual[mask]
        p = predicted[mask]
        if task == "volatility":
            log_y = np.log(np.maximum(y, 1e-8))
            log_p = np.log(np.maximum(p, 1e-8))
            rows.append(
                {
                    "rmse_log": float(np.sqrt(np.mean((log_y - log_p) ** 2))),
                    "mae_log": float(np.mean(np.abs(log_y - log_p))),
                    "mae_raw": float(np.mean(np.abs(y - p))),
                    "rmse_raw": float(np.sqrt(np.mean((y - p) ** 2))),
                    "spearman": _spearman(y, p),
                    "r2": _r2(y, p),
                }
            )
        else:
            rows.append(
                {
                    "mae_raw": float(np.mean(np.abs(y - p))),
                    "rmse_raw": float(np.sqrt(np.mean((y - p) ** 2))),
                    "spearman": _spearman(y, p),
                    "r2": _r2(y, p),
                    "sign_accuracy": float(np.mean(np.sign(y) == np.sign(p))),
                }
            )
    return {key: float(np.mean([row[key] for row in rows])) for key in rows[0]}
