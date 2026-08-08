from __future__ import annotations

import numpy as np
import pytest

from synthfinance.downstream.contracts import SealedTestAccessError, TargetTransform
from synthfinance.downstream.evaluation import equal_ticker_metrics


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
