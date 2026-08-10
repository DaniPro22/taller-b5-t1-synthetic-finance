"""Deliberately simple NumPy generator implementing contract 2.0.1."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from synthfinance.data.civil_materialization import CivilMaterializedBatch
from synthfinance.models.base import BaseSyntheticGenerator
from synthfinance.models.baseline.calibration import CalibrationResult, FeatureCalibration
from synthfinance.models.checkpoints import (
    CHECKPOINT_MANIFEST_NAME,
    create_manifest,
    load_manifest,
    write_manifest,
)
from synthfinance.models.contracts import (
    GenerationMode,
    RawGeneratedBatch,
    RunContext,
    TrainingResult,
    WindowBatch,
)
from synthfinance.models.seeding import seed_matrix


class BaselineSimpleGenerator(BaseSyntheticGenerator):
    """Persistence/interpolation plus train-only Gaussian innovations."""

    generator_id = "baseline_simple"
    contract_version = "2.0.1"

    def __init__(self, calibration: CalibrationResult | None = None) -> None:
        self.calibration = calibration
        self._civil_context: CivilMaterializedBatch | None = None
        self._last_context: RunContext | None = None
        self._fit_result: TrainingResult | None = None

    @classmethod
    def get_contract_version(cls) -> str:
        return cls.contract_version

    def get_capabilities(self) -> dict[str, Any]:
        return {
            "implementation_status": "implemented_reference",
            "supported_modes": ["causal_nowcast", "bridge_reconstruction"],
            "supported_calendars": ["civil_daily"],
            "framework": "numpy",
            "generated_features": 25,
        }

    def _fit_impl(
        self,
        train_batch: WindowBatch,
        validation_batch: WindowBatch | None,
        context: RunContext,
    ) -> TrainingResult:
        if self.calibration is None:
            raise ValueError("official-event calibration must be supplied before fit")
        self._last_context = context
        best = int(np.argmin(self.calibration.validation_scores))
        result = TrainingResult(
            status="completed",
            epochs_completed=len(self.calibration.noise_grid),
            best_epoch=best,
            train_loss_history=tuple(0.0 for _ in self.calibration.noise_grid),
            validation_loss_history=self.calibration.validation_scores,
            warnings=self.calibration.warnings,
            checkpoint_relative_path=Path("checkpoints/best"),
            seed=context.base_seed,
            train_split_hash=train_batch.content_hash(),
            validation_split_hash=(
                validation_batch.content_hash() if validation_batch is not None else "0" * 64
            ),
            config_hash=context.config_hash,
            input_feature_schema_hash=context.input_feature_schema_hash,
            generated_feature_schema_hash=context.generated_feature_schema_hash,
            framework_metadata={"framework": "numpy", "method": "simple_reference"},
            duration_seconds=0.0,
        )
        self._fit_result = result
        return result

    def sample_materialized(
        self,
        materialized: CivilMaterializedBatch,
        num_samples: int,
        context: RunContext,
    ) -> RawGeneratedBatch:
        self._civil_context = materialized
        try:
            return self.sample_raw(materialized.batch, num_samples, context)
        finally:
            self._civil_context = None

    def _parameter(self, ticker: str, sector: str, feature: str) -> FeatureCalibration:
        if self.calibration is None:
            raise ValueError("baseline has not been calibrated")
        variable_id = feature.split("__", 1)[0].removeprefix("macro_").removeprefix("fundamental_")
        lookup = {item.key: item for item in self.calibration.parameters}
        if feature.startswith("macro_"):
            return lookup[f"macro:{variable_id}"]
        for key in (
            f"ticker:{ticker}:{variable_id}",
            f"sector:{sector}:{variable_id}",
            f"global:{variable_id}",
        ):
            if key in lookup:
                return lookup[key]
        raise ValueError(f"no fallback calibration for {ticker}:{variable_id}")

    def _sample_raw_impl(
        self,
        conditioning_batch: WindowBatch,
        num_samples: int,
        context: RunContext,
    ) -> RawGeneratedBatch:
        if self.calibration is None or self._civil_context is None:
            raise ValueError("sample_materialized must supply explicit Phase-10 masks")
        civil = self._civil_context
        if civil.batch is not conditioning_batch:
            raise ValueError("bound civil context differs from conditioning batch")
        if context.mode is GenerationMode.CAUSAL and context.as_of_timestamp is None:
            raise ValueError("causal_nowcast requires as_of_timestamp")
        samples, (batch, steps, _) = num_samples, conditioning_batch.shape
        output = np.zeros((samples, batch, steps, 25), dtype="float32")
        seeds = seed_matrix(
            base_seed=context.base_seed,
            generator_id=self.generator_id,
            run_id=context.run_id,
            split=conditioning_batch.split,
            window_ids=conditioning_batch.window_ids,
            num_samples=num_samples,
        )
        for sample_index in range(samples):
            for batch_index in range(batch):
                rng = np.random.Generator(np.random.PCG64(int(seeds[sample_index, batch_index])))
                for feature_index, feature in enumerate(conditioning_batch.generated_feature_names):
                    parameter = self._parameter(
                        conditioning_batch.ticker[batch_index],
                        conditioning_batch.sector[batch_index],
                        feature,
                    )
                    anchor_mask = civil.anchor_mask[batch_index, :, feature_index].astype(bool)
                    generate = civil.generation_mask[batch_index, :, feature_index].astype(bool)
                    applicable = conditioning_batch.applicable_mask[
                        batch_index, :, feature_index
                    ].astype(bool)
                    base = np.full(steps, parameter.profile_level, dtype="float64")
                    anchor_indices = np.flatnonzero(anchor_mask)
                    anchor_values = conditioning_batch.values[
                        batch_index, anchor_indices, feature_index
                    ].astype("float64")
                    if anchor_indices.size:
                        if context.mode is GenerationMode.BRIDGE and anchor_indices.size >= 2:
                            base = np.interp(np.arange(steps), anchor_indices, anchor_values)
                        else:
                            last = -1
                            current = parameter.profile_level
                            for step in range(steps):
                                if anchor_mask[step]:
                                    current = float(
                                        conditioning_batch.values[batch_index, step, feature_index]
                                    )
                                    last = step
                                base[step] = current + parameter.drift * max(0, step - last)
                    scale = (
                        0.0
                        if parameter.constant_feature
                        else parameter.innovation_scale * self.calibration.selected_noise_multiplier
                    )
                    noise = rng.normal(0.0, scale, size=steps)
                    if context.mode is GenerationMode.BRIDGE:
                        noise[anchor_mask] = 0.0
                    candidate = base + noise
                    candidate[anchor_mask] = anchor_values
                    candidate[~applicable] = 0.0
                    # Positions outside generation are official anchors or non-applicable.
                    candidate[~generate & ~anchor_mask] = 0.0
                    output[sample_index, batch_index, :, feature_index] = candidate.astype(
                        "float32"
                    )
        return RawGeneratedBatch(
            generator_id=self.generator_id,
            run_id=context.run_id,
            raw_model_values=output,
            sample_seeds=seeds,
            input_feature_names=conditioning_batch.input_feature_names,
            conditioning_feature_names=conditioning_batch.conditioning_feature_names,
            generated_feature_names=conditioning_batch.generated_feature_names,
            input_feature_schema_hash=conditioning_batch.input_feature_schema_hash,
            generated_feature_schema_hash=conditioning_batch.generated_feature_schema_hash,
            generated_feature_indices=conditioning_batch.generated_feature_indices,
            input_feature_calendar_ids=conditioning_batch.input_feature_calendar_ids,
            timestamps=conditioning_batch.timestamps,
            window_ids=conditioning_batch.window_ids,
            mode=conditioning_batch.mode,
            calendar_id=conditioning_batch.calendar_id,
            source_manifest_hash=conditioning_batch.source_manifest_hash,
            lineage=tuple(
                {
                    "method": "baseline_simple",
                    "sample_index": index,
                    "noise_multiplier": self.calibration.selected_noise_multiplier,
                    "structural_fit_split": "train",
                }
                for index in range(num_samples)
            ),
        )

    def save(self, checkpoint_dir: Path) -> None:
        if self.calibration is None or self._last_context is None or self._fit_result is None:
            raise ValueError("fit must complete before save")
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        payload = checkpoint_dir / "parameters.npz"
        encoded = json.dumps(self.calibration.to_dict(), sort_keys=True)
        if payload.exists():
            with np.load(payload, allow_pickle=False) as existing:
                if str(existing["calibration_json"].item()) != encoded:
                    raise ValueError("refusing to overwrite incompatible baseline parameters")
        else:
            np.savez(payload, calibration_json=np.asarray(encoded))
        if (checkpoint_dir / CHECKPOINT_MANIFEST_NAME).exists():
            load_manifest(
                checkpoint_dir,
                expected_generator_id=self.generator_id,
                expected_contract_version=self.contract_version,
            )
            return
        context = self._last_context
        manifest = create_manifest(
            checkpoint_dir=checkpoint_dir,
            payload_paths=(payload,),
            metadata={
                "contract_version": self.contract_version,
                "generator_id": self.generator_id,
                "implementation_version": "1.0.0",
                "framework": "numpy",
                "framework_version": np.__version__,
                "config_hash": context.config_hash,
                "input_feature_schema_hash": context.input_feature_schema_hash,
                "generated_feature_schema_hash": context.generated_feature_schema_hash,
                "transform_state_hash": context.transform_state_hash,
                "constraint_registry_hash": context.constraint_registry_hash,
                "train_split_hash": self._fit_result.train_split_hash,
                "validation_split_hash": self._fit_result.validation_split_hash,
                "seed": context.base_seed,
                "mode": context.mode,
                "calendar_id": context.calendar_id,
            },
        )
        write_manifest(checkpoint_dir, manifest)

    @classmethod
    def load(cls, checkpoint_dir: Path) -> BaselineSimpleGenerator:
        load_manifest(
            checkpoint_dir,
            expected_generator_id=cls.generator_id,
            expected_contract_version=cls.contract_version,
        )
        with np.load(checkpoint_dir / "parameters.npz", allow_pickle=False) as payload:
            data = json.loads(str(payload["calibration_json"].item()))
        calibration = CalibrationResult(
            parameters=tuple(FeatureCalibration(**item) for item in data["parameters"]),
            noise_grid=tuple(data["noise_grid"]),
            validation_scores=tuple(data["validation_scores"]),
            selected_noise_multiplier=float(data["selected_noise_multiplier"]),
            criterion=str(data["criterion"]),
            train_event_count=int(data["train_event_count"]),
            validation_event_count=int(data["validation_event_count"]),
            deduplicated_event_count=int(data["deduplicated_event_count"]),
            warnings=tuple(data["warnings"]),
            validation_diagnostics=tuple(data.get("validation_diagnostics", ())),
            tie_break=str(data.get("tie_break", "lowest_multiplier")),
            validation_event_diagnostics=tuple(data.get("validation_event_diagnostics", ())),
            validation_nll_distribution=data.get("validation_nll_distribution", {}),
        )
        return cls(calibration)
