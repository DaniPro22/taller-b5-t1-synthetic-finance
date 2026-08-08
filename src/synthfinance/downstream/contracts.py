"""Contracts and the central sealed-test guard for Phase 11."""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256

import numpy as np

TEST_STATUS = "sealed_not_evaluated"
TRAIN_SPLITS = ("train",)
TRAIN_VALIDATION_SPLITS = ("train", "validation")


class DownstreamContractError(ValueError):
    """Raised when a downstream contract would be violated."""


class SealedTestAccessError(DownstreamContractError):
    """Raised before any test value or label can be materialized."""


class AccessMode(StrEnum):
    METADATA_ONLY = "metadata_only"
    TRAIN_ONLY = "train_only"
    TRAIN_VALIDATION = "train_validation"
    AUTHORIZED_TEST_EVALUATION = "authorized_test_evaluation"


@dataclass(frozen=True)
class SplitAccessGuard:
    """One central policy for every read, fit, selection, evaluation and write."""

    authorized_test_evaluation: bool = False

    def allowed_for_mode(self, mode: AccessMode) -> tuple[str, ...]:
        if mode == AccessMode.METADATA_ONLY:
            return ()
        if mode == AccessMode.TRAIN_ONLY:
            return TRAIN_SPLITS
        if mode == AccessMode.TRAIN_VALIDATION:
            return TRAIN_VALIDATION_SPLITS
        if not self.authorized_test_evaluation:
            raise SealedTestAccessError("authorized_test_evaluation is disabled in Phase 11")
        return ("test",)

    def validate_requested(
        self,
        allowed_splits: Sequence[str] | None,
        *,
        operation: str,
        mode: AccessMode = AccessMode.TRAIN_VALIDATION,
    ) -> tuple[str, ...]:
        expected = self.allowed_for_mode(mode)
        if mode == AccessMode.METADATA_ONLY:
            if allowed_splits:
                raise DownstreamContractError("metadata_only cannot request row splits")
            return expected
        if allowed_splits is None:
            allowed_splits = TRAIN_VALIDATION_SPLITS
        requested = tuple(dict.fromkeys(str(item) for item in allowed_splits))
        if not requested:
            raise DownstreamContractError(f"{operation}: allowed_splits cannot be empty")
        unknown = set(requested).difference({"train", "validation", "test"})
        if unknown:
            raise DownstreamContractError(f"{operation}: unknown splits {sorted(unknown)}")
        if "test" in requested and not self.authorized_test_evaluation:
            raise SealedTestAccessError(f"{operation}: test is sealed during Phase 11")
        if not set(requested).issubset(expected):
            raise DownstreamContractError(
                f"{operation}: {requested} exceeds mode {mode.value} access {expected}"
            )
        return requested

    def validate_materialized(
        self,
        actual_splits: Iterable[str],
        allowed_splits: Sequence[str],
        *,
        operation: str,
    ) -> None:
        actual = {str(item) for item in actual_splits}
        if "test" in actual and not self.authorized_test_evaluation:
            raise SealedTestAccessError(f"{operation}: materialized rows contain sealed split=test")
        unexpected = actual.difference(allowed_splits)
        if unexpected:
            raise DownstreamContractError(
                f"{operation}: materialized unexpected splits {sorted(unexpected)}"
            )

    def validate_output_path(self, name: str) -> None:
        lowered = name.lower()
        if "test" in lowered and ("prediction" in lowered or "metric" in lowered):
            raise SealedTestAccessError(f"Phase 11 cannot write test artifact: {name}")


@dataclass(frozen=True)
class ParquetMetadata:
    path_name: str
    columns: tuple[str, ...]
    structural_schema_hash: str
    registered_rows: int | None
    metadata_only_access: bool = True
    test_value_access: bool = False
    test_label_access: bool = False


@dataclass(frozen=True)
class DownstreamFeatureSchema:
    version: str
    feature_names: tuple[str, ...]
    value_feature_names: tuple[str, ...]
    generated_feature_names: tuple[str, ...]
    generated_mask_names: tuple[str, ...]
    observed_mask_names: tuple[str, ...]
    applicable_mask_names: tuple[str, ...]
    staleness_names: tuple[str, ...]
    release_flag_names: tuple[str, ...]
    filing_flag_names: tuple[str, ...]
    market_new_observation_flag_names: tuple[str, ...]
    semantic_schema_hash: str
    generated_feature_schema_hash: str

    @property
    def feature_count(self) -> int:
        return len(self.feature_names)

    def to_dict(self) -> dict[str, object]:
        return {
            "version": self.version,
            "axis_order": ["batch", "time", "feature"],
            "dtype": "float32",
            "feature_count": self.feature_count,
            "feature_names": list(self.feature_names),
            "value_feature_names": list(self.value_feature_names),
            "generated_feature_names": list(self.generated_feature_names),
            "generated_mask_names": list(self.generated_mask_names),
            "observed_mask_names": list(self.observed_mask_names),
            "applicable_mask_names": list(self.applicable_mask_names),
            "staleness_names": list(self.staleness_names),
            "release_flag_names": list(self.release_flag_names),
            "filing_flag_names": list(self.filing_flag_names),
            "market_new_observation_flag_names": list(self.market_new_observation_flag_names),
            "generated_feature_schema_hash": self.generated_feature_schema_hash,
            "forbidden": [
                "labels",
                "targets",
                "target_is_valid",
                "raw_price_levels",
                "adjusted_price_levels",
                "technical_timestamps",
                "lineage",
                "data_origin",
                "generator_id",
                "generator_run_id",
                "sample_id",
                "projection_cost",
                "warnings",
            ],
            "semantic_schema_hash": self.semantic_schema_hash,
        }


def canonical_hash(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class TargetTransform:
    task: str
    mean: float
    std: float
    epsilon: float = 1e-8
    fit_split: str = "train"

    @classmethod
    def fit(cls, task: str, values: np.ndarray, splits: Sequence[str]) -> TargetTransform:
        actual = set(map(str, splits))
        if actual != {"train"}:
            raise DownstreamContractError(
                f"target transform fit requires train only, received {sorted(actual)}"
            )
        array = np.asarray(values, dtype=np.float64)
        if task == "volatility":
            array = np.log(np.maximum(array, 1e-8))
        if not np.isfinite(array).all():
            raise DownstreamContractError("target transform received non-finite values")
        std = float(np.std(array, ddof=0))
        return cls(task=task, mean=float(np.mean(array)), std=std if std > 0 else 1.0)

    def forward(self, values: np.ndarray) -> np.ndarray:
        array = np.asarray(values, dtype=np.float64)
        if self.task == "volatility":
            array = np.log(np.maximum(array, self.epsilon))
        return (array - self.mean) / self.std

    def inverse(self, standardized: np.ndarray) -> np.ndarray:
        transformed = np.asarray(standardized, dtype=np.float64) * self.std + self.mean
        if self.task != "volatility":
            return transformed
        maximum_log = float(np.log(np.finfo(np.float64).max))
        if not np.isfinite(transformed).all() or (transformed > maximum_log).any():
            raise DownstreamContractError("volatility inverse would overflow float64")
        return np.exp(transformed)

    def inverse_transformed(self, standardized: np.ndarray) -> np.ndarray:
        return np.asarray(standardized, dtype=np.float64) * self.std + self.mean

    def to_dict(self) -> dict[str, object]:
        return {
            "task": self.task,
            "transform": "log_floor_then_standardize"
            if self.task == "volatility"
            else "standardize",
            "epsilon": self.epsilon if self.task == "volatility" else None,
            "mean_train": self.mean,
            "std_train": self.std,
            "fit_split": self.fit_split,
        }
