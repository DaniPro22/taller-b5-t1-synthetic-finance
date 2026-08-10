"""Canonical generator batch and interface contracts."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from synthfinance.constraints.registry import load_constraint_registry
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
from synthfinance.models.materialization import load_feature_schema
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
        input_feature_schema_hash=batch.input_feature_schema_hash,
        generated_feature_schema_hash=batch.generated_feature_schema_hash,
        run_dir=Path("artifacts/runs/contract-test/models/test_generator"),
    )


class ContractGenerator(BaseSyntheticGenerator):
    generator_id = "test_generator"
    contract_version = "2.0.1"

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
            input_feature_schema_hash=train_batch.input_feature_schema_hash,
            generated_feature_schema_hash=train_batch.generated_feature_schema_hash,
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
        generated_values = batch.values[:, :, batch.generated_feature_indices]
        samples = np.repeat(generated_values[None, ...], num_samples, axis=0).astype("float32")
        return RawGeneratedBatch(
            generator_id=self.generator_id,
            run_id=context.run_id,
            raw_model_values=samples,
            sample_seeds=seeds,
            input_feature_names=batch.input_feature_names,
            conditioning_feature_names=batch.conditioning_feature_names,
            generated_feature_names=batch.generated_feature_names,
            input_feature_schema_hash=batch.input_feature_schema_hash,
            generated_feature_schema_hash=batch.generated_feature_schema_hash,
            generated_feature_indices=batch.generated_feature_indices,
            input_feature_calendar_ids=batch.input_feature_calendar_ids,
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
    assert generator_batch.input_feature_names[0] == "macro_initial_jobless_claims__scaled"
    assert len(generator_batch.input_feature_names) == 28
    assert len(generator_batch.conditioning_feature_names) == 28
    assert len(generator_batch.generated_feature_names) == 25
    assert generator_batch.generated_feature_indices == tuple(range(25))
    assert generator_batch.input_feature_calendar_ids[:25] == (CalendarId.CIVIL_DAILY,) * 25
    assert generator_batch.input_feature_calendar_ids[25:] == (CalendarId.XNYS,) * 3
    assert all("target" not in name for name in generator_batch.input_feature_names)
    assert all("adjclose" not in name.lower() for name in generator_batch.input_feature_names)
    assert not any(name.startswith("market_") for name in generator_batch.generated_feature_names)
    assert (
        generator_batch.input_feature_schema_hash
        == "393c3eac8b7955887b2429d6e486c9d13251273df5ddb84a33bd1d67aecdd59f"
    )
    assert (
        generator_batch.generated_feature_schema_hash
        == "8750c1bae3cb9a33d2fddbb5cd5db1f1198bee6fdf033183417764483f1478d6"
    )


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
    assert generator_batch.calendar_id is CalendarId.CIVIL_DAILY


def test_raw_and_generated_batch_axes_are_distinct(generator_batch: WindowBatch) -> None:
    generator = ContractGenerator()
    raw = generator.sample_raw(generator_batch, 2, context(generator_batch))
    assert raw.raw_model_values.shape == (2, 2, 3, 25)
    assert raw.input_feature_names == generator_batch.input_feature_names
    assert raw.conditioning_feature_names == generator_batch.conditioning_feature_names
    assert raw.generated_feature_names == generator_batch.generated_feature_names
    assert raw.input_feature_calendar_ids == generator_batch.input_feature_calendar_ids
    with pytest.raises(ModelContractError, match="F_generated"):
        replace(raw, raw_model_values=np.zeros((2, 2, 3, 28), dtype="float32"))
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
    assert final.projected_original_values.shape == (2, 2, 3, 25)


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


def test_generator_rejects_xnys_grid_for_civil_generated_trajectories(
    generator_batch: WindowBatch,
) -> None:
    generator = ContractGenerator()
    xnys = replace(generator_batch, calendar_id=CalendarId.XNYS)
    with pytest.raises(ValueError, match="civil_daily"):
        generator.sample_raw(xnys, 2, context(xnys))


def test_generated_schema_matches_exact_constraint_domains_and_excludes_market() -> None:
    feature_contract = load_feature_schema()
    macro, fundamentals = load_constraint_registry()
    expected = tuple(
        [f"macro_{entry.variable_id}__scaled" for entry in macro.entries]
        + [f"fundamental_{entry.variable_id}__scaled" for entry in fundamentals.entries]
    )
    assert len(macro.entries) == 15
    assert len(fundamentals.entries) == 10
    assert feature_contract.generated_feature_names == expected
    assert feature_contract.generated_feature_indices == tuple(range(25))
    assert not any(name.startswith("market_") for name in expected)
