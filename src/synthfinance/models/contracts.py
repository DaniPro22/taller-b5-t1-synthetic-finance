"""Framework-agnostic immutable contracts for every future generator."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

import numpy as np

from synthfinance.data.schemas import SplitName

HASH_PATTERN = re.compile(r"^[0-9a-f]{64}$")
ID_PATTERN = re.compile(r"^[a-z][a-z0-9_-]*$")


class ModelContractError(ValueError):
    """Raised when a batch, run or generated output violates the common contract."""


class CalendarId(StrEnum):
    CIVIL_DAILY = "civil_daily"
    XNYS = "XNYS"


class GenerationMode(StrEnum):
    CAUSAL = "causal_nowcast"
    BRIDGE = "bridge_reconstruction"


def feature_schema_hash(feature_names: tuple[str, ...]) -> str:
    """Hash an ordered feature list; order changes are contract changes."""

    encoded = json.dumps(list(feature_names), ensure_ascii=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _require_hash(value: str, field_name: str) -> None:
    if not HASH_PATTERN.fullmatch(value):
        raise ModelContractError(f"{field_name} must be a lowercase SHA-256 hex digest")


def _immutable_array(value: np.ndarray, dtype: np.dtype[Any], field_name: str) -> np.ndarray:
    array = np.asarray(value)
    if array.dtype != dtype:
        raise ModelContractError(f"{field_name} must use dtype {dtype}; got {array.dtype}")
    result = array.copy()
    result.setflags(write=False)
    return result


def _validate_binary(array: np.ndarray, field_name: str) -> None:
    if not np.isin(array, (0, 1)).all():
        raise ModelContractError(f"{field_name} must be binary")


def _safe_relative_path(value: Path, field_name: str) -> None:
    if value.is_absolute() or ".." in value.parts:
        raise ModelContractError(f"{field_name} must be a safe relative path")


@dataclass(frozen=True)
class WindowBatch:
    """One immutable common input batch with canonical axes ``[B,T,F]``."""

    values: np.ndarray
    observed_mask: np.ndarray
    applicable_mask: np.ndarray
    staleness: np.ndarray
    event_flags: np.ndarray
    timestamps: np.ndarray
    window_ids: tuple[str, ...]
    ticker: tuple[str, ...]
    sector: tuple[str, ...]
    split: SplitName
    calendar_id: CalendarId
    mode: GenerationMode
    input_feature_names: tuple[str, ...]
    conditioning_feature_names: tuple[str, ...]
    generated_feature_names: tuple[str, ...]
    input_feature_schema_hash: str
    generated_feature_schema_hash: str
    generated_feature_indices: tuple[int, ...]
    input_feature_calendar_ids: tuple[CalendarId, ...]
    source_manifest_hash: str
    modality_indices: dict[str, tuple[int, ...]]
    lineage: tuple[dict[str, Any], ...]

    def __post_init__(self) -> None:
        values = _immutable_array(self.values, np.dtype("float32"), "values")
        observed = _immutable_array(self.observed_mask, np.dtype("int8"), "observed_mask")
        applicable = _immutable_array(self.applicable_mask, np.dtype("int8"), "applicable_mask")
        staleness = _immutable_array(self.staleness, np.dtype("float32"), "staleness")
        events = _immutable_array(self.event_flags, np.dtype("int8"), "event_flags")
        timestamps = np.asarray(self.timestamps)
        if timestamps.dtype.kind != "M":
            raise ModelContractError("timestamps must be a NumPy datetime64 array")
        timestamps = timestamps.astype("datetime64[ns]", copy=True)
        timestamps.setflags(write=False)
        object.__setattr__(self, "values", values)
        object.__setattr__(self, "observed_mask", observed)
        object.__setattr__(self, "applicable_mask", applicable)
        object.__setattr__(self, "staleness", staleness)
        object.__setattr__(self, "event_flags", events)
        object.__setattr__(self, "timestamps", timestamps)

        if values.ndim != 3:
            raise ModelContractError("values must have canonical shape [B,T,F]")
        batch, steps, input_features = values.shape
        expected = (batch, steps, input_features)
        for field_name, array in (
            ("observed_mask", observed),
            ("applicable_mask", applicable),
            ("staleness", staleness),
            ("event_flags", events),
        ):
            if array.shape != expected:
                raise ModelContractError(f"{field_name} must share shape [B,T,F]")
        if timestamps.shape != (batch, steps):
            raise ModelContractError("timestamps must have shape [B,T]")
        if np.isnat(timestamps).any():
            raise ModelContractError("timestamps cannot contain NaT")
        if steps > 1 and not (np.diff(timestamps, axis=1) > np.timedelta64(0, "ns")).all():
            raise ModelContractError("timestamps must be strictly increasing in every window")
        if not np.isfinite(values).all():
            raise ModelContractError("model-ready values must be finite")
        finite_staleness = staleness[np.isfinite(staleness)]
        if (finite_staleness < 0).any():
            raise ModelContractError("finite staleness values cannot be negative")
        _validate_binary(observed, "observed_mask")
        _validate_binary(applicable, "applicable_mask")
        _validate_binary(events, "event_flags")
        if (
            len(self.input_feature_names) != input_features
            or len(set(self.input_feature_names)) != input_features
        ):
            raise ModelContractError("input_feature_names must be unique and match axis F_input")
        if self.conditioning_feature_names != self.input_feature_names:
            raise ModelContractError("conditioning_feature_names must match all delivered inputs")
        if feature_schema_hash(self.input_feature_names) != self.input_feature_schema_hash:
            raise ModelContractError("input feature order differs from its schema hash")
        if feature_schema_hash(self.generated_feature_names) != self.generated_feature_schema_hash:
            raise ModelContractError("generated feature order differs from its schema hash")
        if len(self.generated_feature_names) != len(set(self.generated_feature_names)):
            raise ModelContractError("generated_feature_names must be unique")
        if any(index < 0 or index >= input_features for index in self.generated_feature_indices):
            raise ModelContractError("generated_feature_indices contain an invalid input index")
        if (
            tuple(self.input_feature_names[index] for index in self.generated_feature_indices)
            != self.generated_feature_names
        ):
            raise ModelContractError("generated_feature_indices do not map input to output order")
        if len(self.generated_feature_names) != 25:
            raise ModelContractError("generated feature axis must contain exactly 25 features")
        if any(name.startswith("market_") for name in self.generated_feature_names):
            raise ModelContractError("market returns are conditioning-only and cannot be generated")
        if len(self.input_feature_calendar_ids) != input_features:
            raise ModelContractError("input_feature_calendar_ids must match axis F_input")
        if any(
            self.input_feature_calendar_ids[index] is not CalendarId.CIVIL_DAILY
            for index in self.generated_feature_indices
        ):
            raise ModelContractError("all generated features must originate on civil_daily")
        _require_hash(self.input_feature_schema_hash, "input_feature_schema_hash")
        _require_hash(self.generated_feature_schema_hash, "generated_feature_schema_hash")
        _require_hash(self.source_manifest_hash, "source_manifest_hash")
        for field_name, items in (
            ("window_ids", self.window_ids),
            ("ticker", self.ticker),
            ("sector", self.sector),
            ("lineage", self.lineage),
        ):
            if len(items) != batch:
                raise ModelContractError(f"{field_name} must contain one item per batch row")
        if len(set(self.window_ids)) != batch:
            raise ModelContractError("window_ids must be unique within a batch")
        covered: list[int] = []
        for modality, indices in self.modality_indices.items():
            if modality not in {"macro", "fundamentals", "market"}:
                raise ModelContractError(f"unknown modality: {modality}")
            if any(index < 0 or index >= input_features for index in indices):
                raise ModelContractError(f"modality {modality} contains an invalid feature index")
            covered.extend(indices)
        if sorted(covered) != list(range(input_features)) or len(set(covered)) != input_features:
            raise ModelContractError("modality_indices must partition the feature axis exactly")
        if any(
            "target" in name.lower() or "adjclose" in name.lower()
            for name in self.input_feature_names
        ):
            raise ModelContractError("labels, targets and adjusted price levels are forbidden")

    @property
    def shape(self) -> tuple[int, int, int]:
        return self.values.shape

    def modality_view(self, modality: str) -> dict[str, Any]:
        if modality not in self.modality_indices:
            raise ModelContractError(f"unknown modality: {modality}")
        indices = self.modality_indices[modality]
        return {
            "values": self.values[:, :, indices],
            "observed_mask": self.observed_mask[:, :, indices],
            "applicable_mask": self.applicable_mask[:, :, indices],
            "staleness": self.staleness[:, :, indices],
            "event_flags": self.event_flags[:, :, indices],
            "feature_names": tuple(self.input_feature_names[index] for index in indices),
        }

    def content_hash(self) -> str:
        digest = hashlib.sha256()
        for array in (
            self.values,
            self.observed_mask,
            self.applicable_mask,
            self.staleness,
            self.event_flags,
            self.timestamps.astype("int64"),
        ):
            digest.update(array.tobytes(order="C"))
        metadata = {
            "window_ids": self.window_ids,
            "ticker": self.ticker,
            "sector": self.sector,
            "split": self.split.value,
            "calendar_id": self.calendar_id.value,
            "mode": self.mode.value,
            "input_feature_names": self.input_feature_names,
            "conditioning_feature_names": self.conditioning_feature_names,
            "generated_feature_names": self.generated_feature_names,
            "input_feature_schema_hash": self.input_feature_schema_hash,
            "generated_feature_schema_hash": self.generated_feature_schema_hash,
            "generated_feature_indices": self.generated_feature_indices,
            "input_feature_calendar_ids": tuple(
                calendar.value for calendar in self.input_feature_calendar_ids
            ),
            "source_manifest_hash": self.source_manifest_hash,
        }
        digest.update(json.dumps(metadata, sort_keys=True, separators=(",", ":")).encode())
        return digest.hexdigest()


@dataclass(frozen=True)
class RawGeneratedBatch:
    """Raw samples with axes ``[S,B,T,F_generated]`` and no constraints."""

    generator_id: str
    run_id: str
    raw_model_values: np.ndarray
    sample_seeds: np.ndarray
    input_feature_names: tuple[str, ...]
    conditioning_feature_names: tuple[str, ...]
    generated_feature_names: tuple[str, ...]
    input_feature_schema_hash: str
    generated_feature_schema_hash: str
    generated_feature_indices: tuple[int, ...]
    input_feature_calendar_ids: tuple[CalendarId, ...]
    timestamps: np.ndarray
    window_ids: tuple[str, ...]
    mode: GenerationMode
    calendar_id: CalendarId
    source_manifest_hash: str
    lineage: tuple[dict[str, Any], ...]

    def __post_init__(self) -> None:
        raw = _immutable_array(self.raw_model_values, np.dtype("float32"), "raw_model_values")
        seeds = _immutable_array(self.sample_seeds, np.dtype("uint64"), "sample_seeds")
        timestamps = np.asarray(self.timestamps)
        if timestamps.dtype.kind != "M":
            raise ModelContractError("generated timestamps must use datetime64")
        timestamps = timestamps.astype("datetime64[ns]", copy=True)
        timestamps.setflags(write=False)
        object.__setattr__(self, "raw_model_values", raw)
        object.__setattr__(self, "sample_seeds", seeds)
        object.__setattr__(self, "timestamps", timestamps)
        if raw.ndim != 4:
            raise ModelContractError("raw_model_values must have shape [S,B,T,F_generated]")
        samples, batch, steps, generated_features = raw.shape
        if samples < 1:
            raise ModelContractError("at least one generated sample is required")
        if seeds.shape != (samples, batch):
            raise ModelContractError("sample_seeds must have shape [S,B]")
        if timestamps.shape != (batch, steps):
            raise ModelContractError("generated timestamps must have shape [B,T]")
        if len(self.window_ids) != batch or len(self.lineage) != samples:
            raise ModelContractError("generated metadata axes do not match S and B")
        if len(self.generated_feature_names) != generated_features:
            raise ModelContractError("generated_feature_names do not match axis F_generated")
        if self.conditioning_feature_names != self.input_feature_names:
            raise ModelContractError("conditioning feature order differs from model inputs")
        if (
            tuple(self.input_feature_names[index] for index in self.generated_feature_indices)
            != self.generated_feature_names
        ):
            raise ModelContractError("generated indices do not map input to output order")
        if feature_schema_hash(self.input_feature_names) != self.input_feature_schema_hash:
            raise ModelContractError("raw output input schema hash is incompatible")
        if feature_schema_hash(self.generated_feature_names) != self.generated_feature_schema_hash:
            raise ModelContractError("raw output generated schema hash is incompatible")
        if any(name.startswith("market_") for name in self.generated_feature_names):
            raise ModelContractError("market returns cannot appear in generated output")
        if len(self.input_feature_calendar_ids) != len(self.input_feature_names):
            raise ModelContractError("raw input feature calendars do not match input features")
        if self.calendar_id is not CalendarId.CIVIL_DAILY:
            raise ModelContractError("generated trajectories must use civil_daily")
        _require_hash(self.input_feature_schema_hash, "input_feature_schema_hash")
        _require_hash(self.generated_feature_schema_hash, "generated_feature_schema_hash")
        _require_hash(self.source_manifest_hash, "source_manifest_hash")
        if not ID_PATTERN.fullmatch(self.generator_id) or not ID_PATTERN.fullmatch(self.run_id):
            raise ModelContractError("generator_id and run_id must be portable identifiers")


@dataclass(frozen=True)
class GeneratedBatch:
    """Common post-processing result retaining raw and projected representations."""

    generator_id: str
    run_id: str
    raw_model_values: np.ndarray
    raw_original_values: np.ndarray
    projected_original_values: np.ndarray
    projected_model_values: np.ndarray | None
    projection_metadata: tuple[dict[str, Any], ...]
    constraint_spec_hash: str
    transform_state_hash: str
    sample_seeds: np.ndarray
    input_feature_names: tuple[str, ...]
    conditioning_feature_names: tuple[str, ...]
    generated_feature_names: tuple[str, ...]
    input_feature_schema_hash: str
    generated_feature_schema_hash: str
    generated_feature_indices: tuple[int, ...]
    input_feature_calendar_ids: tuple[CalendarId, ...]
    timestamps: np.ndarray
    window_ids: tuple[str, ...]
    mode: GenerationMode
    calendar_id: CalendarId
    lineage: tuple[dict[str, Any], ...]

    def __post_init__(self) -> None:
        raw_model = _immutable_array(self.raw_model_values, np.dtype("float32"), "raw_model_values")
        raw_original = _immutable_array(
            self.raw_original_values, np.dtype("float64"), "raw_original_values"
        )
        projected_original = _immutable_array(
            self.projected_original_values,
            np.dtype("float64"),
            "projected_original_values",
        )
        projected_model = None
        if self.projected_model_values is not None:
            projected_model = _immutable_array(
                self.projected_model_values,
                np.dtype("float32"),
                "projected_model_values",
            )
        seeds = _immutable_array(self.sample_seeds, np.dtype("uint64"), "sample_seeds")
        timestamps = np.asarray(self.timestamps).astype("datetime64[ns]", copy=True)
        timestamps.setflags(write=False)
        object.__setattr__(self, "raw_model_values", raw_model)
        object.__setattr__(self, "raw_original_values", raw_original)
        object.__setattr__(self, "projected_original_values", projected_original)
        object.__setattr__(self, "projected_model_values", projected_model)
        object.__setattr__(self, "sample_seeds", seeds)
        object.__setattr__(self, "timestamps", timestamps)
        shape = raw_model.shape
        if raw_model.ndim != 4 or raw_original.shape != shape or projected_original.shape != shape:
            raise ModelContractError("all generated representations must share [S,B,T,F_generated]")
        if projected_model is not None and projected_model.shape != shape:
            raise ModelContractError("projected_model_values must share [S,B,T,F_generated]")
        samples, batch, steps, generated_features = shape
        if seeds.shape != (samples, batch) or timestamps.shape != (batch, steps):
            raise ModelContractError("generated seeds or timestamps have incompatible axes")
        if len(self.generated_feature_names) != generated_features or len(self.window_ids) != batch:
            raise ModelContractError("generated feature/window metadata has incompatible axes")
        if len(self.projection_metadata) != samples or len(self.lineage) != samples:
            raise ModelContractError("projection metadata and lineage require one entry per sample")
        if feature_schema_hash(self.generated_feature_names) != self.generated_feature_schema_hash:
            raise ModelContractError("final generated feature order differs from schema hash")
        if feature_schema_hash(self.input_feature_names) != self.input_feature_schema_hash:
            raise ModelContractError("final input feature order differs from schema hash")
        if self.conditioning_feature_names != self.input_feature_names:
            raise ModelContractError("final conditioning feature order differs from inputs")
        if (
            tuple(self.input_feature_names[index] for index in self.generated_feature_indices)
            != self.generated_feature_names
        ):
            raise ModelContractError("final generated indices do not map input to output")
        if len(self.input_feature_calendar_ids) != len(self.input_feature_names):
            raise ModelContractError("final input feature calendars do not match inputs")
        if self.calendar_id is not CalendarId.CIVIL_DAILY:
            raise ModelContractError("final generated trajectories must use civil_daily")
        for field_name, value in (
            ("constraint_spec_hash", self.constraint_spec_hash),
            ("transform_state_hash", self.transform_state_hash),
            ("input_feature_schema_hash", self.input_feature_schema_hash),
            ("generated_feature_schema_hash", self.generated_feature_schema_hash),
        ):
            _require_hash(value, field_name)


@dataclass(frozen=True)
class RunContext:
    run_id: str
    generator_id: str
    mode: GenerationMode
    calendar_id: CalendarId
    base_seed: int
    split: SplitName
    config_hash: str
    data_manifest_hashes: tuple[tuple[str, str], ...]
    transform_state_hash: str
    constraint_registry_hash: str
    input_feature_schema_hash: str
    generated_feature_schema_hash: str
    run_dir: Path
    as_of_timestamp: datetime | None = None

    def __post_init__(self) -> None:
        if not ID_PATTERN.fullmatch(self.run_id) or not ID_PATTERN.fullmatch(self.generator_id):
            raise ModelContractError("run_id and generator_id must be portable identifiers")
        if self.base_seed < 0:
            raise ModelContractError("base_seed must be non-negative")
        for field_name, value in (
            ("config_hash", self.config_hash),
            ("transform_state_hash", self.transform_state_hash),
            ("constraint_registry_hash", self.constraint_registry_hash),
            ("input_feature_schema_hash", self.input_feature_schema_hash),
            ("generated_feature_schema_hash", self.generated_feature_schema_hash),
        ):
            _require_hash(value, field_name)
        for name, value in self.data_manifest_hashes:
            if not name:
                raise ModelContractError("data manifest names cannot be empty")
            _require_hash(value, f"data_manifest_hashes[{name}]")
        _safe_relative_path(self.run_dir, "run_dir")
        expected = Path("artifacts") / "runs" / self.run_id / "models" / self.generator_id
        if self.run_dir != expected:
            raise ModelContractError("run_dir differs from the frozen portable template")
        if self.as_of_timestamp is not None:
            stamp = self.as_of_timestamp
            if stamp.tzinfo is None or stamp.utcoffset() is None:
                raise ModelContractError("as_of_timestamp must be timezone-aware")


@dataclass(frozen=True)
class TrainingResult:
    status: str
    epochs_completed: int
    best_epoch: int | None
    train_loss_history: tuple[float, ...]
    validation_loss_history: tuple[float, ...]
    warnings: tuple[str, ...]
    checkpoint_relative_path: Path | None
    seed: int
    train_split_hash: str
    validation_split_hash: str
    config_hash: str
    input_feature_schema_hash: str
    generated_feature_schema_hash: str
    framework_metadata: dict[str, str]
    duration_seconds: float

    def __post_init__(self) -> None:
        if self.epochs_completed < 0 or self.seed < 0 or self.duration_seconds < 0:
            raise ModelContractError("training counters, seed and duration cannot be negative")
        if self.best_epoch is not None and not 0 <= self.best_epoch <= self.epochs_completed:
            raise ModelContractError("best_epoch is outside completed epochs")
        if self.checkpoint_relative_path is not None:
            _safe_relative_path(self.checkpoint_relative_path, "checkpoint_relative_path")
        for field_name, value in (
            ("train_split_hash", self.train_split_hash),
            ("validation_split_hash", self.validation_split_hash),
            ("config_hash", self.config_hash),
            ("input_feature_schema_hash", self.input_feature_schema_hash),
            ("generated_feature_schema_hash", self.generated_feature_schema_hash),
        ):
            _require_hash(value, field_name)


def assert_batches_compatible(left: WindowBatch, right: WindowBatch) -> None:
    fields = (
        "input_feature_names",
        "conditioning_feature_names",
        "generated_feature_names",
        "input_feature_schema_hash",
        "generated_feature_schema_hash",
        "generated_feature_indices",
        "input_feature_calendar_ids",
        "calendar_id",
        "mode",
    )
    for field_name in fields:
        if getattr(left, field_name) != getattr(right, field_name):
            raise ModelContractError(f"batches differ in {field_name}")


def assert_causal_anchors(
    mode: GenerationMode,
    available_at_timestamps: np.ndarray,
    as_of_timestamp: np.datetime64,
) -> None:
    if mode is GenerationMode.CAUSAL:
        available = np.asarray(available_at_timestamps).astype("datetime64[ns]")
        if (available > np.datetime64(as_of_timestamp, "ns")).any():
            raise ModelContractError("causal_nowcast cannot consume future anchors")


def assert_downstream_compatible(mode: GenerationMode) -> None:
    if mode is GenerationMode.BRIDGE:
        raise ModelContractError("bridge_reconstruction is forbidden for downstream")


def finalize_generated_batch(
    raw: RawGeneratedBatch,
    *,
    raw_original_values: np.ndarray,
    projected_original_values: np.ndarray,
    projected_model_values: np.ndarray | None,
    projection_metadata: tuple[dict[str, Any], ...],
    constraint_spec_hash: str,
    transform_state_hash: str,
    lineage: tuple[dict[str, Any], ...],
) -> GeneratedBatch:
    """Common post-processing boundary; concrete models only return raw samples."""

    return GeneratedBatch(
        generator_id=raw.generator_id,
        run_id=raw.run_id,
        raw_model_values=raw.raw_model_values,
        raw_original_values=raw_original_values,
        projected_original_values=projected_original_values,
        projected_model_values=projected_model_values,
        projection_metadata=projection_metadata,
        constraint_spec_hash=constraint_spec_hash,
        transform_state_hash=transform_state_hash,
        sample_seeds=raw.sample_seeds,
        input_feature_names=raw.input_feature_names,
        conditioning_feature_names=raw.conditioning_feature_names,
        generated_feature_names=raw.generated_feature_names,
        input_feature_schema_hash=raw.input_feature_schema_hash,
        generated_feature_schema_hash=raw.generated_feature_schema_hash,
        generated_feature_indices=raw.generated_feature_indices,
        input_feature_calendar_ids=raw.input_feature_calendar_ids,
        timestamps=raw.timestamps,
        window_ids=raw.window_ids,
        mode=raw.mode,
        calendar_id=raw.calendar_id,
        lineage=lineage,
    )
