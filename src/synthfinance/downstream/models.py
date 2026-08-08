"""The three frozen Phase-11 candidate model families."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np

from synthfinance.downstream.contracts import DownstreamContractError, SplitAccessGuard


def derive_downstream_seed(
    base_seed: int,
    *,
    task: str,
    candidate_id: str,
    repetition: int,
    split: str,
    run_id: str,
) -> int:
    payload = "\x1f".join(
        map(str, (base_seed, task, candidate_id, repetition, split, run_id))
    ).encode()
    return int.from_bytes(sha256(payload).digest()[:8], "big", signed=False)


@dataclass
class TrainMeanRegressor:
    mean_: float | None = None

    def fit(self, y: np.ndarray, *, splits: np.ndarray) -> TrainMeanRegressor:
        if set(map(str, splits)) != {"train"}:
            raise DownstreamContractError("train_mean fit requires train only")
        self.mean_ = float(np.mean(np.asarray(y, dtype=np.float64)))
        return self

    def predict(self, count: int) -> np.ndarray:
        if self.mean_ is None:
            raise DownstreamContractError("train_mean is not fitted")
        return np.full(count, self.mean_, dtype=np.float64)

    @property
    def parameter_count(self) -> int:
        return 1


@dataclass
class NumpyRidgeRegressor:
    alpha: float
    coefficients_: np.ndarray | None = None
    intercept_: float | None = None

    def fit(self, x: np.ndarray, y: np.ndarray, *, splits: np.ndarray) -> NumpyRidgeRegressor:
        if set(map(str, splits)) != {"train"}:
            raise DownstreamContractError("Ridge fit requires train only")
        features = np.asarray(x, dtype=np.float64)
        target = np.asarray(y, dtype=np.float64)
        means = np.mean(features, axis=0)
        y_mean = float(np.mean(target))
        centered = features - means
        gram = centered.T @ centered
        gram.flat[:: gram.shape[0] + 1] += float(self.alpha)
        rhs = centered.T @ (target - y_mean)
        try:
            coefficients = np.linalg.solve(gram, rhs)
        except np.linalg.LinAlgError:
            coefficients = np.linalg.pinv(gram) @ rhs
        self.coefficients_ = coefficients
        self.intercept_ = y_mean - float(means @ coefficients)
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        if self.coefficients_ is None or self.intercept_ is None:
            raise DownstreamContractError("Ridge is not fitted")
        return np.asarray(x, dtype=np.float64) @ self.coefficients_ + self.intercept_

    @property
    def parameter_count(self) -> int:
        return 0 if self.coefficients_ is None else int(len(self.coefficients_) + 1)

    def save(self, directory: Path) -> None:
        if self.coefficients_ is None or self.intercept_ is None:
            raise DownstreamContractError("cannot save an unfitted Ridge")
        directory.mkdir(parents=True, exist_ok=True)
        np.savez(
            directory / "ridge_parameters.npz",
            coefficients=self.coefficients_,
            intercept=np.asarray([self.intercept_], dtype=np.float64),
            alpha=np.asarray([self.alpha], dtype=np.float64),
        )

    @classmethod
    def load(cls, directory: Path) -> NumpyRidgeRegressor:
        with np.load(directory / "ridge_parameters.npz", allow_pickle=False) as payload:
            model = cls(alpha=float(payload["alpha"][0]))
            model.coefficients_ = np.asarray(payload["coefficients"], dtype=np.float64)
            model.intercept_ = float(payload["intercept"][0])
        return model


def require_torch() -> Any:
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError(
            "causal_tcn_small requires the optional downstream extra: pip install -e .[downstream]"
        ) from exc
    return torch


def build_causal_tcn(
    *, input_features: int, static_features: int, channels: int, dropout: float
) -> Any:
    torch = require_torch()
    nn = torch.nn

    class _CausalConv1d(nn.Module):
        def __init__(self, width: int, dilation: int) -> None:
            super().__init__()
            self.pad = (3 - 1) * dilation
            self.conv = nn.Conv1d(width, width, kernel_size=3, dilation=dilation)

        def forward(self, x: Any) -> Any:
            return self.conv(torch.nn.functional.pad(x, (self.pad, 0)))

    class _ResidualBlock(nn.Module):
        def __init__(self, width: int, dilation: int) -> None:
            super().__init__()
            self.conv = _CausalConv1d(width, dilation)
            self.activation = nn.ReLU()
            self.dropout = nn.Dropout(dropout)

        def forward(self, x: Any) -> Any:
            return x + self.dropout(self.activation(self.conv(x)))

    class _CausalTCN(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.input_projection = nn.Conv1d(input_features, channels, kernel_size=1)
            self.blocks = nn.Sequential(_ResidualBlock(channels, 1), _ResidualBlock(channels, 2))
            self.head = nn.Linear(channels + static_features, 1)

        def forward(self, dynamic: Any, static: Any) -> Any:
            hidden = self.input_projection(dynamic.transpose(1, 2))
            hidden = self.blocks(hidden)[:, :, -1]
            return self.head(torch.cat([hidden, static], dim=1)).squeeze(1)

    return _CausalTCN()


def configure_torch_determinism(seed: int) -> Any:
    torch = require_torch()
    torch.manual_seed(seed % (2**63 - 1))
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
    return torch


def save_tcn(model: Any, directory: Path, metadata: dict[str, object]) -> None:
    torch = require_torch()
    directory.mkdir(parents=True, exist_ok=True)
    payload_path = directory / "state_dict.pt"
    torch.save(model.state_dict(), payload_path)
    digest = sha256(payload_path.read_bytes()).hexdigest()
    manifest = {**metadata, "payload": payload_path.name, "payload_sha256": digest}
    (directory / "checkpoint_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def load_tcn(
    directory: Path,
    *,
    input_features: int,
    static_features: int,
    channels: int,
    dropout: float,
) -> Any:
    torch = require_torch()
    manifest = json.loads((directory / "checkpoint_manifest.json").read_text(encoding="utf-8"))
    path = directory / str(manifest["payload"])
    if sha256(path.read_bytes()).hexdigest() != manifest["payload_sha256"]:
        raise DownstreamContractError("TCN checkpoint hash mismatch")
    model = build_causal_tcn(
        input_features=input_features,
        static_features=static_features,
        channels=channels,
        dropout=dropout,
    )
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    model.eval()
    return model


def assert_fit_splits(splits: np.ndarray) -> None:
    guard = SplitAccessGuard()
    guard.validate_materialized(splits, ["train"], operation="model fit")
