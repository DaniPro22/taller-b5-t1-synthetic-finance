from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from synthfinance.downstream.contracts import (
    DownstreamContractError,
    DownstreamFeatureSchema,
    canonical_hash,
)
from synthfinance.downstream.dataset import WindowRecord
from synthfinance.downstream.pipeline import adapt_causal_synthetic_record
from synthfinance.downstream.storage import write_json


def _schema() -> DownstreamFeatureSchema:
    generated = tuple(f"macro_x{i}__scaled" for i in range(25))
    values = generated + tuple(f"market_x{i}__scaled" for i in range(3))
    contexts = tuple(f"context_{i}" for i in range(103))
    masks = tuple(item.replace("__scaled", "__generated_mask") for item in generated)
    names = values + contexts + masks
    return DownstreamFeatureSchema(
        "1",
        names,
        values,
        generated,
        masks,
        (),
        (),
        (),
        (),
        (),
        (),
        canonical_hash(names),
        canonical_hash(generated),
    )


def _record(values: np.ndarray, timestamp: pd.Timestamp) -> WindowRecord:
    return WindowRecord(values, 0.2, -0.1, "CVX", "Energy", "validation", "w1", timestamp)


def _metadata(schema: DownstreamFeatureSchema, timestamp: pd.Timestamp) -> dict[str, object]:
    return {
        "data_origin": "synthetic",
        "generator_id": "baseline_simple",
        "generator_run_id": "run-1",
        "sample_id": 4,
        "mode": "causal_nowcast",
        "generation_as_of_timestamp": timestamp,
        "max_available_at_used": timestamp,
        "generated_feature_names": list(schema.generated_feature_names),
        "generated_feature_schema_hash": schema.generated_feature_schema_hash,
        "source_generation_hash": "source",
        "constraint_hash": "constraints",
        "transform_hash": "transforms",
    }


def test_adapter_substitutes_25_preserves_three_returns_and_sample_identity() -> None:
    schema = _schema()
    original = np.zeros((60, 156), dtype=np.float32)
    original[:, 25:28] = 7.0
    generated = np.ones((60, 25), dtype=np.float32)
    timestamp = pd.Timestamp("2020-01-02T21:00:01Z")
    output = adapt_causal_synthetic_record(
        original=_record(original, timestamp),
        generated_values=generated,
        schema=schema,
        metadata=_metadata(schema, timestamp),
    )
    assert np.all(output.values[:, :25] == 1)
    assert np.all(output.values[:, 25:28] == 7)
    assert np.all(output.values[:, -25:] == 1)
    assert output.sample_id == 4
    assert output.label_volatility == 0.2
    assert output.label_return == -0.1


def test_adapter_rejects_bridge_and_future_generation() -> None:
    schema = _schema()
    values = np.zeros((60, 156), dtype=np.float32)
    generated = np.zeros((60, 25), dtype=np.float32)
    decision = pd.Timestamp("2020-01-02T21:00:01Z")
    with pytest.raises(DownstreamContractError):
        metadata = _metadata(schema, decision)
        metadata["mode"] = "bridge_reconstruction"
        adapt_causal_synthetic_record(
            original=_record(values, decision),
            generated_values=generated,
            schema=schema,
            metadata=metadata,
        )
    with pytest.raises(DownstreamContractError):
        metadata = _metadata(schema, decision)
        metadata["generation_as_of_timestamp"] = decision + pd.Timedelta(days=1)
        adapt_causal_synthetic_record(
            original=_record(values, decision),
            generated_values=generated,
            schema=schema,
            metadata=metadata,
        )


def test_productive_adapter_rejects_missing_sample_schema_and_return_substitution() -> None:
    schema = _schema()
    timestamp = pd.Timestamp("2020-01-02T21:00:01Z")
    original = np.zeros((60, 156), dtype=np.float32)
    generated = np.zeros((60, 25), dtype=np.float32)
    for mutation in ("sample_id", "generated_feature_schema_hash"):
        metadata = _metadata(schema, timestamp)
        metadata.pop(mutation)
        with pytest.raises(DownstreamContractError):
            adapt_causal_synthetic_record(
                original=_record(original, timestamp),
                generated_values=generated,
                schema=schema,
                metadata=metadata,
            )
    metadata = _metadata(schema, timestamp)
    metadata["generated_feature_names"] = [*schema.generated_feature_names[:-1], "market_return"]
    with pytest.raises(DownstreamContractError):
        adapt_causal_synthetic_record(
            original=_record(original, timestamp),
            generated_values=generated,
            schema=schema,
            metadata=metadata,
        )


def test_json_artifact_bytes_are_portable_and_hashable(tmp_path) -> None:
    payload = {"semantic_schema_hash": "stable", "feature_names": ["a", "b"]}
    output = tmp_path / "schema.json"
    write_json(output, payload)
    expected = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    assert output.read_bytes() == expected
    assert b"\r\n" not in output.read_bytes()
