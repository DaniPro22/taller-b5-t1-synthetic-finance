"""Common inverse-transform, constraint projection and sample storage layer."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from synthfinance.constraints.base import ConstraintMode, ProjectionRequest, TransformContext
from synthfinance.constraints.projection import project
from synthfinance.constraints.registry import load_constraint_registry, registry_hash
from synthfinance.data.civil_materialization import CivilMaterializedBatch
from synthfinance.data.transformations import canonical_hash, file_sha256
from synthfinance.models.contracts import (
    GeneratedBatch,
    GenerationMode,
    RawGeneratedBatch,
    finalize_generated_batch,
)


def _state_map(state: dict[str, Any]) -> dict[tuple[str | None, str], dict[str, Any]]:
    return {(item.get("ticker"), item["feature_id"]): item for item in state["parameters"]}


def postprocess_generated_batch(
    raw: RawGeneratedBatch,
    materialized: CivilMaterializedBatch,
    transform_state: dict[str, Any],
) -> GeneratedBatch:
    """Invert and project exactly 25 generated features in the common layer."""

    if raw.window_ids != materialized.batch.window_ids:
        raise ValueError("raw output and civil contexts refer to different windows")
    macro, fundamentals = load_constraint_registry()
    specs = {item.variable_id: item for item in (*macro.specs(), *fundamentals.specs())}
    constraint_hash = registry_hash(macro, fundamentals)
    transform_hash = canonical_hash(transform_state)
    states = _state_map(transform_state)
    shape = raw.raw_model_values.shape
    raw_original = np.zeros(shape, dtype="float64")
    projected_original = np.zeros(shape, dtype="float64")
    projected_model = np.zeros(shape, dtype="float32")
    metadata: list[dict[str, Any]] = []
    all_lineage: list[dict[str, Any]] = []
    mode = ConstraintMode.CAUSAL if raw.mode is GenerationMode.CAUSAL else ConstraintMode.BRIDGE
    for sample_index in range(shape[0]):
        sample_records: list[dict[str, Any]] = []
        for batch_index in range(shape[1]):
            dates = tuple(pd.to_datetime(raw.timestamps[batch_index]).date)
            as_of = pd.Timestamp(raw.timestamps[batch_index, -1], tz="UTC")
            for feature_index, feature in enumerate(raw.generated_feature_names):
                variable_id = (
                    feature.split("__", 1)[0].removeprefix("macro_").removeprefix("fundamental_")
                )
                ticker_key = (
                    materialized.batch.ticker[batch_index]
                    if feature.startswith("fundamental_")
                    else None
                )
                state = states.get((ticker_key, variable_id)) or states[(None, variable_id)]
                transform_context = TransformContext(
                    semantic_transform=state["semantic_transform"],
                    median=float(state["median"]),
                    scale=float(state["scale"]),
                )
                anchors = list(materialized.point_anchors[batch_index][feature_index])
                anchors.extend(
                    item.as_anchor()
                    for item in materialized.aggregate_contexts[batch_index]
                    if item.feature_index == feature_index
                )
                applicable = materialized.batch.applicable_mask[
                    batch_index, :, feature_index
                ].astype("int8")
                request = ProjectionRequest(
                    values=raw.raw_model_values[sample_index, batch_index, :, feature_index],
                    dates=dates,
                    spec=specs[variable_id],
                    mode=mode,
                    anchors=tuple(anchors),
                    as_of_timestamp=as_of,
                    applicable_mask=applicable,
                    observed_mask=applicable.copy(),
                    input_space="model",
                    transform_context=transform_context,
                )
                try:
                    result = project(request)
                except ValueError as exc:
                    raise ValueError(
                        f"projection failed for {raw.window_ids[batch_index]}:{variable_id}: {exc}"
                    ) from exc
                if not result.converged:
                    raise ValueError(f"projection failed for {variable_id}: {result.warnings}")
                raw_original[sample_index, batch_index, :, feature_index] = result.raw_value
                projected_original[sample_index, batch_index, :, feature_index] = (
                    result.projected_value
                )
                if result.projected_model_value is None:
                    raise ValueError("common projection did not return model-space values")
                projected_model[sample_index, batch_index, :, feature_index] = (
                    result.projected_model_value.astype("float32")
                )
                sample_records.append(
                    {
                        "window_id": raw.window_ids[batch_index],
                        "feature": variable_id,
                        "raw_residual": result.raw_residual,
                        "projected_residual": result.projected_residual,
                        "projection_cost": result.projection_cost,
                        "converged": result.converged,
                        "warnings": list(result.warnings),
                        "constraint_ids": list(result.constraint_ids),
                    }
                )
        metadata.append({"sample_id": sample_index, "projections": sample_records})
        all_lineage.append(
            {
                **raw.lineage[sample_index],
                "common_projection": True,
                "constraint_registry_hash": constraint_hash,
                "transform_state_hash": transform_hash,
            }
        )
    return finalize_generated_batch(
        raw,
        raw_original_values=raw_original,
        projected_original_values=projected_original,
        projected_model_values=projected_model,
        projection_metadata=tuple(metadata),
        constraint_spec_hash=constraint_hash,
        transform_state_hash=transform_hash,
        lineage=tuple(all_lineage),
    )


def generated_batch_to_long(
    generated: GeneratedBatch,
    materialized: CivilMaterializedBatch,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for sample_id in range(generated.raw_model_values.shape[0]):
        for batch_index, window_id in enumerate(generated.window_ids):
            for time_index, timestamp in enumerate(generated.timestamps[batch_index]):
                for feature_index, feature in enumerate(generated.generated_feature_names):
                    rows.append(
                        {
                            "run_id": generated.run_id,
                            "generator_id": generated.generator_id,
                            "sample_id": sample_id,
                            "sample_seed": int(generated.sample_seeds[sample_id, batch_index]),
                            "window_id": window_id,
                            "ticker": materialized.batch.ticker[batch_index],
                            "sector": materialized.batch.sector[batch_index],
                            "split": materialized.batch.split.value,
                            "mode": generated.mode.value,
                            "timestamp": pd.Timestamp(timestamp, tz="UTC"),
                            "feature_name": feature,
                            "raw_model_value": float(
                                generated.raw_model_values[
                                    sample_id, batch_index, time_index, feature_index
                                ]
                            ),
                            "raw_original_value": float(
                                generated.raw_original_values[
                                    sample_id, batch_index, time_index, feature_index
                                ]
                            ),
                            "projected_original_value": float(
                                generated.projected_original_values[
                                    sample_id, batch_index, time_index, feature_index
                                ]
                            ),
                            "projected_model_value": float(
                                generated.projected_model_values[
                                    sample_id, batch_index, time_index, feature_index
                                ]
                            )
                            if generated.projected_model_values is not None
                            else None,
                            "conditioning_observed_mask": int(
                                materialized.conditioning_observed_mask[
                                    batch_index, time_index, feature_index
                                ]
                            ),
                            "applicable_mask": int(
                                materialized.applicable_mask[batch_index, time_index, feature_index]
                            ),
                            "anchor_mask": int(
                                materialized.anchor_mask[batch_index, time_index, feature_index]
                            ),
                            "generation_mask": int(
                                materialized.generation_mask[batch_index, time_index, feature_index]
                            ),
                        }
                    )
    return pd.DataFrame(rows)


def write_partitioned_samples(frame: pd.DataFrame, root: Path) -> dict[str, Any]:
    root.mkdir(parents=True, exist_ok=True)
    files: dict[str, Any] = {}
    for (split, ticker), group in frame.groupby(["split", "ticker"], sort=True):
        path = root / f"split={split}" / f"ticker={ticker}" / "samples.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        group.to_parquet(path, index=False)
        files[path.relative_to(root).as_posix()] = {
            "rows": len(group),
            "sha256": file_sha256(path),
            "bytes": path.stat().st_size,
        }
    return files
