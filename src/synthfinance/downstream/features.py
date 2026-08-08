"""Causal feature summaries and train-only scaling for Ridge."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from synthfinance.downstream.contracts import DownstreamContractError, DownstreamFeatureSchema


def _indices(schema: DownstreamFeatureSchema, names: Sequence[str]) -> list[int]:
    lookup = {name: idx for idx, name in enumerate(schema.feature_names)}
    return [lookup[name] for name in names]


def summarize_window(
    values: np.ndarray, schema: DownstreamFeatureSchema
) -> tuple[np.ndarray, list[str]]:
    """Summarize only the 60 causal rows supplied by the frozen index."""

    array = np.asarray(values, dtype=np.float64)
    if array.shape != (60, schema.feature_count):
        raise DownstreamContractError(
            f"Ridge summary expects (60,{schema.feature_count}), got {array.shape}"
        )
    result: list[float] = []
    names: list[str] = []
    value_idx = _indices(schema, schema.value_feature_names)
    block = array[:, value_idx]
    statistics = {
        "last": block[-1],
        "mean": np.mean(block, axis=0),
        "std": np.std(block, axis=0, ddof=0),
        "min": np.min(block, axis=0),
        "max": np.max(block, axis=0),
        "range": np.max(block, axis=0) - np.min(block, axis=0),
        "last_minus_first": block[-1] - block[0],
    }
    for stat_name, stat_values in statistics.items():
        result.extend(stat_values.tolist())
        names.extend(f"{name}::{stat_name}" for name in schema.value_feature_names)

    for category, category_names in (
        ("observed_proportion", schema.observed_mask_names),
        ("applicable_proportion", schema.applicable_mask_names),
        ("generated_proportion", schema.generated_mask_names),
    ):
        idx = _indices(schema, category_names)
        vals = np.mean(array[:, idx], axis=0)
        result.extend(vals.tolist())
        names.extend(f"{name}::{category}" for name in category_names)

    staleness_idx = _indices(schema, schema.staleness_names)
    staleness = array[:, staleness_idx]
    for category, vals in (
        ("last", staleness[-1]),
        ("max", np.max(staleness, axis=0)),
    ):
        result.extend(vals.tolist())
        names.extend(f"{name}::{category}" for name in schema.staleness_names)

    for category, category_names in (
        ("release_count", schema.release_flag_names),
        ("filing_count", schema.filing_flag_names),
    ):
        idx = _indices(schema, category_names)
        vals = np.sum(array[:, idx], axis=0)
        result.extend(vals.tolist())
        names.extend(f"{name}::{category}" for name in category_names)
    output = np.asarray(result, dtype=np.float64)
    if not np.isfinite(output).all():
        raise DownstreamContractError("summary contains non-finite values")
    return output, names


def static_one_hot(
    ticker: str,
    sector: str,
    *,
    tickers: Sequence[str],
    sectors: Sequence[str],
) -> np.ndarray:
    if ticker not in tickers or sector not in sectors:
        raise DownstreamContractError(f"unknown static identity {ticker}/{sector}")
    vector = np.zeros(len(tickers) + len(sectors), dtype=np.float64)
    vector[list(tickers).index(ticker)] = 1.0
    vector[len(tickers) + list(sectors).index(sector)] = 1.0
    return vector


@dataclass(frozen=True)
class SummaryScaler:
    mean: np.ndarray
    std: np.ndarray
    feature_names: tuple[str, ...]
    constant_feature_names: tuple[str, ...]
    fit_split: str = "train"

    @classmethod
    def fit(
        cls, values: np.ndarray, feature_names: Sequence[str], splits: Sequence[str]
    ) -> SummaryScaler:
        if set(map(str, splits)) != {"train"}:
            raise DownstreamContractError("summary scaler fit requires train only")
        array = np.asarray(values, dtype=np.float64)
        mean = np.mean(array, axis=0)
        raw_std = np.std(array, axis=0, ddof=0)
        constant = tuple(
            name for name, scale in zip(feature_names, raw_std, strict=True) if scale == 0.0
        )
        std = np.where(raw_std > 0, raw_std, 1.0)
        return cls(
            mean=mean,
            std=std,
            feature_names=tuple(feature_names),
            constant_feature_names=constant,
        )

    def transform(self, values: np.ndarray) -> np.ndarray:
        return (np.asarray(values, dtype=np.float64) - self.mean) / self.std

    def inverse(self, values: np.ndarray) -> np.ndarray:
        return np.asarray(values, dtype=np.float64) * self.std + self.mean

    def to_dict(self) -> dict[str, object]:
        return {
            "fit_split": self.fit_split,
            "feature_names": list(self.feature_names),
            "mean": self.mean.tolist(),
            "std": self.std.tolist(),
            "constant_features": list(self.constant_feature_names),
        }
