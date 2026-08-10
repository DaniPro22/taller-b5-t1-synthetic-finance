"""Framework-neutral generator interface and safe validation boundary."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from synthfinance.data.schemas import SplitName
from synthfinance.models.contracts import (
    CalendarId,
    RawGeneratedBatch,
    RunContext,
    TrainingResult,
    WindowBatch,
    assert_batches_compatible,
)


class BaseSyntheticGenerator(ABC):
    """Stable boundary implemented by each future generator."""

    generator_id: str
    contract_version: str

    def fit(
        self,
        train_batch: WindowBatch,
        validation_batch: WindowBatch | None,
        context: RunContext,
    ) -> TrainingResult:
        if train_batch.split is not SplitName.TRAIN:
            raise ValueError("fit train_batch must belong to train; test access is forbidden")
        if validation_batch is not None:
            if validation_batch.split is not SplitName.VALIDATION:
                raise ValueError(
                    "fit validation_batch must belong to validation; test is forbidden"
                )
            assert_batches_compatible(train_batch, validation_batch)
        self._validate_context(train_batch, context)
        return self._fit_impl(train_batch, validation_batch, context)

    def sample_raw(
        self,
        conditioning_batch: WindowBatch,
        num_samples: int,
        context: RunContext,
    ) -> RawGeneratedBatch:
        if num_samples < 1:
            raise ValueError("num_samples must be at least one")
        self._validate_context(conditioning_batch, context)
        before = conditioning_batch.content_hash()
        result = self._sample_raw_impl(conditioning_batch, num_samples, context)
        if conditioning_batch.content_hash() != before:
            raise RuntimeError("generator modified the immutable conditioning batch")
        if result.generator_id != self.generator_id:
            raise ValueError("raw output generator_id differs from implementation")
        if result.input_feature_names != conditioning_batch.input_feature_names:
            raise ValueError("generator silently changed input feature order")
        if result.conditioning_feature_names != conditioning_batch.conditioning_feature_names:
            raise ValueError("generator silently changed conditioning feature order")
        if result.generated_feature_names != conditioning_batch.generated_feature_names:
            raise ValueError("generator silently changed generated feature order")
        if result.input_feature_calendar_ids != conditioning_batch.input_feature_calendar_ids:
            raise ValueError("generator silently changed feature source calendars")
        if result.input_feature_schema_hash != conditioning_batch.input_feature_schema_hash:
            raise ValueError("generator output input schema hash differs from conditioning")
        if result.generated_feature_schema_hash != conditioning_batch.generated_feature_schema_hash:
            raise ValueError("generator output generated schema hash differs from contract")
        expected_shape = (
            conditioning_batch.shape[0],
            conditioning_batch.shape[1],
            len(conditioning_batch.generated_feature_names),
        )
        if result.raw_model_values.shape[1:] != expected_shape:
            raise ValueError("generator raw output must preserve [B,T,F_generated]")
        return result

    def _validate_context(self, batch: WindowBatch, context: RunContext) -> None:
        if batch.calendar_id is not CalendarId.CIVIL_DAILY:
            raise ValueError("common generators require a civil_daily materialized batch")
        if context.generator_id != self.generator_id:
            raise ValueError("RunContext generator_id differs from implementation")
        if context.split is not batch.split:
            raise ValueError("RunContext split differs from batch split")
        if context.mode is not batch.mode or context.calendar_id is not batch.calendar_id:
            raise ValueError("RunContext mode/calendar differs from batch")
        if context.input_feature_schema_hash != batch.input_feature_schema_hash:
            raise ValueError("RunContext input feature schema differs from batch")
        if context.generated_feature_schema_hash != batch.generated_feature_schema_hash:
            raise ValueError("RunContext generated feature schema differs from batch")

    @abstractmethod
    def _fit_impl(
        self,
        train_batch: WindowBatch,
        validation_batch: WindowBatch | None,
        context: RunContext,
    ) -> TrainingResult:
        """Framework implementation hook after common safety checks."""

    @abstractmethod
    def _sample_raw_impl(
        self,
        conditioning_batch: WindowBatch,
        num_samples: int,
        context: RunContext,
    ) -> RawGeneratedBatch:
        """Return only raw model values; common code owns projection."""

    @abstractmethod
    def save(self, checkpoint_dir: Path) -> None:
        """Save a safe framework payload beneath a validated run directory."""

    @classmethod
    @abstractmethod
    def load(cls, checkpoint_dir: Path) -> BaseSyntheticGenerator:
        """Load after validating the common checkpoint manifest."""

    @abstractmethod
    def get_capabilities(self) -> dict[str, Any]:
        """Return declared modes, calendars and framework metadata."""

    @classmethod
    @abstractmethod
    def get_contract_version(cls) -> str:
        """Return the implemented common contract version."""


class GeneratorStub(BaseSyntheticGenerator):
    """Importable placeholder that cannot train, sample or persist state."""

    contract_version = "2.0.1"

    def _unimplemented(self, operation: str) -> NotImplementedError:
        return NotImplementedError(
            f"{self.generator_id} is a Phase 9 contractual stub; implement {operation} "
            f"in src/synthfinance/models/{self.generator_id}/ during its authorized model phase"
        )

    def _fit_impl(self, train_batch, validation_batch, context):  # type: ignore[no-untyped-def]
        raise self._unimplemented("fit")

    def _sample_raw_impl(self, conditioning_batch, num_samples, context):  # type: ignore[no-untyped-def]
        raise self._unimplemented("sample_raw")

    def save(self, checkpoint_dir: Path) -> None:
        raise self._unimplemented("save")

    @classmethod
    def load(cls, checkpoint_dir: Path) -> GeneratorStub:
        raise NotImplementedError(
            f"{cls.generator_id} is a Phase 9 contractual stub; load is not implemented"
        )

    def get_capabilities(self) -> dict[str, Any]:
        return {
            "implementation_status": "stub",
            "supported_modes": ["causal_nowcast", "bridge_reconstruction"],
            "supported_calendars": ["civil_daily", "XNYS"],
            "framework": None,
        }

    @classmethod
    def get_contract_version(cls) -> str:
        return cls.contract_version
