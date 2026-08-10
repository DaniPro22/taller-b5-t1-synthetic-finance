from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from synthfinance.data.civil_materialization import CivilMaterializedBatch
from synthfinance.data.schemas import SplitName
from synthfinance.models.baseline.calibration import CalibrationResult, FeatureCalibration
from synthfinance.models.baseline.model import BaselineSimpleGenerator
from synthfinance.models.contracts import RunContext


def _calibration(feature_names: tuple[str, ...]) -> CalibrationResult:
    parameters = []
    for feature in feature_names:
        variable = feature.split("__", 1)[0].removeprefix("macro_").removeprefix("fundamental_")
        key = f"macro:{variable}" if feature.startswith("macro_") else f"global:{variable}"
        parameters.append(
            FeatureCalibration(
                key,
                variable,
                "macro" if feature.startswith("macro_") else "fundamentals",
                key.split(":")[0],
                0.001,
                0.01,
                0.0,
                10,
                "fixture",
                False,
            )
        )
    return CalibrationResult(
        tuple(parameters), (0.5, 1.0), (2.0, 1.0), 1.0, "fixture", 100, 10, 110, ()
    )


def _context(batch, tmp_path: Path | None = None) -> RunContext:  # type: ignore[no-untyped-def]
    return RunContext(
        run_id="baseline-test",
        generator_id="baseline_simple",
        mode=batch.mode,
        calendar_id=batch.calendar_id,
        base_seed=20260731,
        split=batch.split,
        as_of_timestamp=datetime(2024, 1, 1, tzinfo=UTC),
        config_hash="a" * 64,
        data_manifest_hashes=(("fixture", "b" * 64),),
        transform_state_hash="c" * 64,
        constraint_registry_hash="d" * 64,
        input_feature_schema_hash=batch.input_feature_schema_hash,
        generated_feature_schema_hash=batch.generated_feature_schema_hash,
        run_dir=Path("artifacts/runs/baseline-test/models/baseline_simple"),
    )


def _civil365(generator_batch) -> CivilMaterializedBatch:  # type: ignore[no-untyped-def]
    batch_size, _, features = generator_batch.shape
    values = np.repeat(generator_batch.values[:, :1, :], 365, axis=1)
    observed = np.ones((batch_size, 365, features), dtype="int8")
    applicable = np.ones_like(observed)
    timestamps = np.tile(
        np.arange("2023-01-01", "2024-01-01", dtype="datetime64[D]")[:365],
        (batch_size, 1),
    ).astype("datetime64[ns]")
    batch = replace(
        generator_batch,
        values=values.astype("float32"),
        observed_mask=observed,
        applicable_mask=applicable,
        staleness=np.zeros_like(values, dtype="float32"),
        event_flags=np.zeros_like(observed),
        timestamps=timestamps,
    )
    anchor = np.zeros((batch_size, 365, 25), dtype="int8")
    anchor[:, 0, :] = 1
    generation = np.ones_like(anchor)
    generation[:, 0, :] = 0
    return CivilMaterializedBatch(
        batch=batch,
        anchor_mask=anchor,
        generation_mask=generation,
        market_new_observation_flag=np.zeros((batch_size, 365, 3), dtype="int8"),
        aggregate_contexts=tuple(() for _ in range(batch_size)),
        point_anchors=tuple(tuple(() for _ in range(25)) for _ in range(batch_size)),
    )


def test_baseline_outputs_25_features_and_does_not_use_observed_as_generation(
    generator_batch,
) -> None:  # type: ignore[no-untyped-def]
    civil = _civil365(generator_batch)
    model = BaselineSimpleGenerator(_calibration(civil.batch.generated_feature_names))
    validation = replace(civil.batch, split=SplitName.VALIDATION)
    model.fit(civil.batch, validation, _context(civil.batch))
    first = model.sample_materialized(civil, 2, _context(civil.batch))
    second = model.sample_materialized(civil, 2, _context(civil.batch))
    assert first.raw_model_values.shape == (2, 2, 365, 25)
    assert np.array_equal(first.raw_model_values, second.raw_model_values)
    assert not any(name.startswith("market_") for name in first.generated_feature_names)
    assert np.any(first.raw_model_values[:, :, 1:, :] != 0)


def test_baseline_save_load_round_trip(generator_batch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    civil = _civil365(generator_batch)
    model = BaselineSimpleGenerator(_calibration(civil.batch.generated_feature_names))
    validation = replace(civil.batch, split=SplitName.VALIDATION)
    model.fit(civil.batch, validation, _context(civil.batch))
    checkpoint = tmp_path / "checkpoint"
    model.save(checkpoint)
    loaded = BaselineSimpleGenerator.load(checkpoint)
    expected = model.sample_materialized(civil, 2, _context(civil.batch))
    actual = loaded.sample_materialized(civil, 2, _context(civil.batch))
    assert np.array_equal(expected.raw_model_values, actual.raw_model_values)
