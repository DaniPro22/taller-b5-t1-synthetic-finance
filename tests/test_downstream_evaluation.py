from __future__ import annotations

import numpy as np
import pytest

from synthfinance.downstream.contracts import (
    DownstreamContractError,
    SealedTestAccessError,
    TargetTransform,
)
from synthfinance.downstream.evaluation import equal_ticker_metrics, volatility_persistence


def test_label_transforms_fit_train_only_and_invert() -> None:
    raw = np.asarray([0.1, 0.2, 0.3])
    for task in ("volatility", "return"):
        transform = TargetTransform.fit(task, raw, ["train"] * 3)
        assert np.allclose(transform.inverse(transform.forward(raw)), raw)


def test_metrics_equal_weight_tickers_and_reject_test() -> None:
    actual = np.asarray([1.0, 2.0, 100.0])
    predicted = np.asarray([1.0, 2.0, 0.0])
    result = equal_ticker_metrics(
        task="return", actual_raw=actual, predicted_raw=predicted, tickers=["A", "A", "B"]
    )
    assert result["mae_raw"] == 50.0
    with pytest.raises(SealedTestAccessError):
        equal_ticker_metrics(
            task="return",
            actual_raw=actual,
            predicted_raw=predicted,
            tickers=["A", "A", "B"],
            split="test",
        )


def test_manual_metrics_are_ticker_balanced_not_window_pooled() -> None:
    actual = np.asarray([0.0, 0.0, 0.0, 10.0])
    predicted = np.asarray([1.0, 1.0, 1.0, 14.0])
    result = equal_ticker_metrics(
        task="return", actual_raw=actual, predicted_raw=predicted, tickers=["A", "A", "A", "B"]
    )
    assert result["mae_raw"] == pytest.approx((1.0 + 4.0) / 2.0)
    assert result["mae_raw"] != pytest.approx(np.mean(np.abs(actual - predicted)))
    assert result["sign_accuracy"] == pytest.approx((0.0 + 1.0) / 2.0)


def test_constant_predictions_and_low_variance_r2_are_finite() -> None:
    result = equal_ticker_metrics(
        task="return",
        actual_raw=np.asarray([1.0, 1.0]),
        predicted_raw=np.asarray([1.0, 1.0]),
        tickers=["A", "A"],
    )
    assert result["spearman"] == 0.0
    assert result["r2"] == 0.0


def test_target_inverse_preserves_return_scale_sign_and_blocks_log_overflow() -> None:
    raw = np.asarray([-0.2, 0.1, 0.3])
    transform = TargetTransform.fit("return", raw, ["train"] * 3)
    assert np.allclose(transform.inverse(transform.forward(raw)), raw)
    volatility = TargetTransform.fit("volatility", np.asarray([0.1, 0.2]), ["train"] * 2)
    with pytest.raises(DownstreamContractError, match="overflow"):
        volatility.inverse(np.asarray([1e308]))


def test_metrics_reject_nonfinite_values() -> None:
    with pytest.raises(DownstreamContractError, match="finite"):
        equal_ticker_metrics(
            task="return",
            actual_raw=np.asarray([1.0, np.nan]),
            predicted_raw=np.asarray([1.0, 2.0]),
            tickers=["A", "A"],
        )


def test_volatility_persistence_uses_exactly_last_20_past_returns() -> None:
    returns = np.arange(1, 31, dtype=np.float64) / 1000.0
    expected = np.sqrt((252.0 / 20.0) * np.sum(returns[-20:] ** 2))
    assert volatility_persistence(returns) == pytest.approx(expected)
    changed_old_history = returns.copy()
    changed_old_history[:10] = 999.0
    assert volatility_persistence(changed_old_history) == pytest.approx(expected)
