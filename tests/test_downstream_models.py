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


def test_ridge_recovers_linear_relation_and_beats_train_mean() -> None:
    rng = np.random.default_rng(123)
    x = rng.normal(size=(256, 3))
    y = 2.5 * x[:, 0] - 0.75 * x[:, 1] + 0.4
    splits = np.asarray(["train"] * len(y))
    ridge = NumpyRidgeRegressor(0.01).fit(x, y, splits=splits)
    mean = TrainMeanRegressor().fit(y, splits=splits)
    ridge_mae = float(np.mean(np.abs(y - ridge.predict(x))))
    mean_mae = float(np.mean(np.abs(y - mean.predict(len(y)))))
    assert ridge_mae < 0.01
    assert ridge_mae < mean_mae * 0.05


def test_ridge_constant_target_matches_train_mean_without_exploding() -> None:
    rng = np.random.default_rng(7)
    x = rng.normal(size=(64, 5))
    y = np.full(64, -0.25)
    ridge = NumpyRidgeRegressor(0.1).fit(x, y, splits=np.asarray(["train"] * 64))
    prediction = ridge.predict(x)
    assert np.isfinite(prediction).all()
    assert np.allclose(prediction, y)
    assert np.linalg.norm(ridge.coefficients_) < 1e-12


def test_permuted_labels_degrade_ridge_signal_recovery() -> None:
    rng = np.random.default_rng(21)
    x = rng.normal(size=(512, 4))
    y = 3.0 * x[:, 0] - x[:, 2]
    split = 384
    splits = np.asarray(["train"] * split)
    fitted = NumpyRidgeRegressor(0.1).fit(x[:split], y[:split], splits=splits)
    permuted = NumpyRidgeRegressor(0.1).fit(x[:split], rng.permutation(y[:split]), splits=splits)
    normal_mae = float(np.mean(np.abs(y[split:] - fitted.predict(x[split:]))))
    permuted_mae = float(np.mean(np.abs(y[split:] - permuted.predict(x[split:]))))
    assert normal_mae < permuted_mae * 0.1


def test_tcn_is_causal_at_every_intermediate_representation() -> None:
    torch = pytest.importorskip("torch")
    torch.manual_seed(9)
    model = build_causal_tcn(input_features=3, static_features=2, channels=8, dropout=0.0)
    model.eval()
    original = torch.randn(2, 60, 3)
    changed = original.clone()
    changed[:, 31:, :] += 1000.0
    left = model.encode_sequence(original)
    right = model.encode_sequence(changed)
    assert torch.equal(left[:, :31, :], right[:, :31, :])


def test_tcn_can_overfit_small_deterministic_dataset() -> None:
    torch = pytest.importorskip("torch")
    torch.manual_seed(12)
    model = build_causal_tcn(input_features=3, static_features=2, channels=16, dropout=0.1)
    dynamic = torch.randn(48, 60, 3)
    static = torch.randn(48, 2)
    target = 1.5 * dynamic[:, -1, 0] - 0.5 * static[:, 0]
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.01, weight_decay=1e-4)
    loss_fn = torch.nn.HuberLoss(delta=1.0)
    model.train()
    initial = float(loss_fn(model(dynamic, static), target).detach())
    for _ in range(250):
        optimizer.zero_grad(set_to_none=True)
        loss = loss_fn(model(dynamic, static), target)
        loss.backward()
        optimizer.step()
    model.eval()
    final = float(loss_fn(model(dynamic, static), target).detach())
    assert final < initial * 0.1
    assert final < 0.02
