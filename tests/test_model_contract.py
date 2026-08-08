"""Canonical generator batch and interface contracts."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from synthfinance.data.schemas import SplitName
from synthfinance.models.base import BaseSyntheticGenerator
from synthfinance.models.contracts import (
    CalendarId,
    GeneratedBatch,
    GenerationMode,
    ModelContractError,
    RawGeneratedBatch,
    RunContext,
    TrainingResult,
    WindowBatch,
    assert_causal_anchors,
    assert_downstream_compatible,
    finalize_generated_batch,
)
from synthfinance.models.seeding import seed_matrix

HASH = "0" * 64


def context(batch: WindowBatch, *, split: SplitName | None = None) -> RunContext:
    actual_split = split or batch.split
    return RunContext(
        run_id="contract-test",
        generator_id="test_generator",
        mode=batch.mode,
        calendar_id=batch.calendar_id,
        base_seed=20260731,
        split=actual_split,
        config_hash=HASH,
        data_manifest_hashes=(("panel", batch.source_manifest_hash),),
        transform_state_hash=HASH,
        constraint_registry_hash=HASH,
        feature_schema_hash=batch.feature_schema_hash,
        run_dir=Path("artifacts/runs/contract-test/models/test_generator"),
    )


class ContractGenerator(BaseSyntheticGenerator):
    generator_id = "test_generator"
    contract_version = "1.0.0"

    def _fit_impl(self, train_batch, validation_batch, context):  # type: ignore[no-untyped-def]
        return TrainingResult(
            status="completed",
            epochs_completed=1,
            best_epoch=1,
            train_loss_history=(1.0,),
            validation_loss_history=(1.1,),
            warnings=(),
            checkpoint_relative_path=Path("checkpoints/best"),
            seed=context.base_seed,
            train_split_hash=train_batch.content_hash(),
            validation_split_hash=validation_batch.content_hash() if validation_batch else HASH,
            config_hash=context.config_hash,
            feature_schema_hash=train_batch.feature_schema_hash,
            framework_metadata={"framework": "numpy"},
            duration_seconds=0.1,
        )

    def _sample_raw_impl(self, batch, num_samples, context):  # type: ignore[no-untyped-def]
        seeds = seed_matrix(
            base_seed=context.base_seed,
            generator_id=self.generator_id,
            run_id=context.run_id,
            split=batch.split,
            window_ids=batch.window_ids,
            num_samples=num_samples,
        )
        samples = np.repeat(batch.values[None, ...], num_samples, axis=0).astype("float32")
        return RawGeneratedBatch(
            generator_id=self.generator_id,
            run_id=context.run_id,
            raw_model_values=samples,
            sample_seeds=seeds,
            feature_names=batch.feature_names,
            feature_schema_hash=batch.feature_schema_hash,
            timestamps=batch.timestamps,
            window_ids=batch.window_ids,
            mode=batch.mode,
            calendar_id=batch.calendar_id,
            source_manifest_hash=batch.source_manifest_hash,
            lineage=tuple({"fixture": True} for _ in range(num_samples)),
        )

    def save(self, checkpoint_dir: Path) -> None:
        raise NotImplementedError

    @classmethod
    def load(cls, checkpoint_dir: Path) -> ContractGenerator:
        raise NotImplementedError

    def get_capabilities(self):  # type: ignore[no-untyped-def]
        return {"framework": "numpy"}

    @classmethod
    def get_contract_version(cls) -> str:
        return cls.contract_version


def test_window_batch_shape_dtypes_masks_and_order(generator_batch: WindowBatch) -> None:
    assert generator_batch.shape == (2, 3, 28)
    assert generator_batch.values.dtype == np.dtype("float32")
    assert generator_batch.observed_mask.dtype == np.dtype("int8")
    assert generator_batch.applicable_mask.dtype == np.dtype("int8")
    assert set(np.unique(generator_batch.observed_mask)) <= {0, 1}
    assert not generator_batch.values.flags.writeable
    assert generator_batch.feature_names[0] == "macro_initial_jobless_claims__scaled"
    assert all("target" not in name for name in generator_batch.feature_names)
    assert all("adjclose" not in name.lower() for name in generator_batch.feature_names)


def test_window_batch_rejects_wrong_dtype_and_nonbinary(generator_batch: WindowBatch) -> None:
    with pytest.raises(ModelContractError, match="dtype float32"):
        replace(generator_batch, values=generator_batch.values.astype("float64"))
    invalid = generator_batch.observed_mask.copy()
    invalid[0, 0, 0] = 2
    with pytest.raises(ModelContractError, match="binary"):
        replace(generator_batch, observed_mask=invalid)


def test_timestamps_must_increase_and_calendar_is_explicit(generator_batch: WindowBatch) -> None:
    invalid = generator_batch.timestamps.copy()
    invalid[0, 1] = invalid[0, 0]
    with pytest.raises(ModelContractError, match="strictly increasing"):
        replace(generator_batch, timestamps=invalid)
    assert generator_batch.calendar_id is CalendarId.XNYS


def test_raw_and_generated_batch_axes_are_distinct(generator_batch: WindowBatch) -> None:
    generator = ContractGenerator()
    raw = generator.sample_raw(generator_batch, 2, context(generator_batch))
    assert raw.raw_model_values.shape == (2, 2, 3, 28)
    assert not hasattr(raw, "quantiles")
    final: GeneratedBatch = finalize_generated_batch(
        raw,
        raw_original_values=raw.raw_model_values.astype("float64"),
        projected_original_values=raw.raw_model_values.astype("float64"),
        projected_model_values=raw.raw_model_values.copy(),
        projection_metadata=({}, {}),
        constraint_spec_hash=HASH,
        transform_state_hash=HASH,
        lineage=({}, {}),
    )
    assert final.raw_model_values.dtype == np.dtype("float32")
    assert final.raw_original_values.dtype == np.dtype("float64")
    assert final.projected_original_values.shape == raw.raw_model_values.shape


def test_fit_accepts_train_validation_and_rejects_test(generator_batch: WindowBatch) -> None:
    generator = ContractGenerator()
    validation = replace(generator_batch, split=SplitName.VALIDATION)
    result = generator.fit(generator_batch, validation, context(generator_batch))
    assert result.status == "completed"
    test = replace(generator_batch, split=SplitName.TEST)
    with pytest.raises(ValueError, match="test"):
        generator.fit(test, None, context(test))


def test_causal_future_anchor_and_bridge_downstream_are_blocked() -> None:
    with pytest.raises(ModelContractError, match="future anchors"):
        assert_causal_anchors(
            GenerationMode.CAUSAL,
            np.array(["2025-01-02"], dtype="datetime64[ns]"),
            np.datetime64("2025-01-01"),
        )
    with pytest.raises(ModelContractError, match="forbidden for downstream"):
        assert_downstream_compatible(GenerationMode.BRIDGE)
