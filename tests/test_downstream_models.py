from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from synthfinance.downstream.contracts import DownstreamContractError
from synthfinance.downstream.models import (
    NumpyRidgeRegressor,
    TrainMeanRegressor,
    build_causal_tcn,
    derive_downstream_seed,
    load_tcn,
    save_tcn,
)


def test_train_mean_and_ridge_use_train_only_and_ridge_roundtrips(tmp_path: Path) -> None:
    y = np.asarray([1.0, 3.0])
    assert TrainMeanRegressor().fit(y, splits=np.asarray(["train", "train"])).mean_ == 2.0
    x = np.asarray([[0.0], [1.0], [2.0]])
    model = NumpyRidgeRegressor(0.1).fit(
        x, np.asarray([0.0, 1.0, 2.0]), splits=np.asarray(["train"] * 3)
    )
    model.save(tmp_path)
    assert np.allclose(model.predict(x), NumpyRidgeRegressor.load(tmp_path).predict(x))
    with pytest.raises(DownstreamContractError):
        model.fit(x, y=np.asarray([0.0, 1.0, 2.0]), splits=np.asarray(["train", "train", "test"]))


def test_seed_is_sha256_stable_and_repetition_sensitive() -> None:
    kwargs = dict(
        base_seed=20260731,
        task="return",
        candidate_id="ridge",
        split="train_validation",
        run_id="run",
    )
    first = derive_downstream_seed(repetition=0, **kwargs)
    assert first == derive_downstream_seed(repetition=0, **kwargs)
    assert first != derive_downstream_seed(repetition=1, **kwargs)


def test_causal_tcn_shape_and_checkpoint_roundtrip(tmp_path: Path) -> None:
    torch = pytest.importorskip("torch")
    torch.manual_seed(7)
    model = build_causal_tcn(input_features=6, static_features=4, channels=8, dropout=0.0)
    model.eval()
    dynamic = torch.randn(2, 60, 6)
    static = torch.randn(2, 4)
    expected = model(dynamic, static).detach().numpy()
    save_tcn(model, tmp_path, {"candidate": "fixture"})
    loaded = load_tcn(tmp_path, input_features=6, static_features=4, channels=8, dropout=0.0)
    assert np.allclose(expected, loaded(dynamic, static).detach().numpy())
