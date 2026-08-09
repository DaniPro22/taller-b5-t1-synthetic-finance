from __future__ import annotations

import json
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from synthfinance.downstream.contracts import (
    DownstreamContractError,
    DownstreamFeatureSchema,
    canonical_hash,
)
from synthfinance.downstream.dataset import WindowRecord
from synthfinance.downstream.pipeline import (
    DownstreamBuildError,
    _evaluation_role_contract,
    _validate_historical_selection_hash,
    adapt_causal_synthetic_record,
)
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
        "feature_set": "synthetic_macro_fundamentals",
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
    for mutation in ("sample_id", "feature_set", "generated_feature_schema_hash"):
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


def test_unconditional_economic_and_utility_roles_are_distinct() -> None:
    config = {
        "evaluation_roles": {
            "unconditional_control": {"volatility": "train_mean", "return": "train_mean"},
            "economic_control": {
                "volatility": "volatility_persistence",
                "return": "train_mean",
            },
            "utility_probe": {
                "volatility": "causal_tcn_small_c16_lr0.001",
                "return": "causal_tcn_small_c32_lr0.0003",
            },
            "utility_probe_selection_pool": {"included_family": "causal_tcn_small"},
        },
        "feature_sets": {
            "market_only": {},
            "original_macro_fundamentals": {},
            "synthetic_macro_fundamentals": {},
        },
    }
    rows = []
    for task, best in (
        ("volatility", "causal_tcn_small_c16_lr0.001"),
        ("return", "causal_tcn_small_c32_lr0.0003"),
    ):
        rows.extend(
            [
                {
                    "task": task,
                    "candidate_id": "train_mean",
                    "family": "train_mean",
                    "primary_metric": 0.5,
                },
                {
                    "task": task,
                    "candidate_id": best,
                    "family": "causal_tcn_small",
                    "primary_metric": 0.6,
                },
                {
                    "task": task,
                    "candidate_id": "causal_tcn_other",
                    "family": "causal_tcn_small",
                    "primary_metric": 0.7,
                },
            ]
        )
    roles = _evaluation_role_contract(
        config,
        pd.DataFrame(rows),
        {"volatility": "train_mean", "return": "train_mean"},
    )
    assert roles["candidate_grid_winner"] == {
        "volatility": "train_mean",
        "return": "train_mean",
    }
    assert roles["unconditional_control"] == {
        "volatility": "train_mean",
        "return": "train_mean",
    }
    assert roles["economic_control"] == {
        "volatility": "volatility_persistence",
        "return": "train_mean",
    }
    assert roles["candidate_grid_winner"]["volatility"] != roles["economic_control"]["volatility"]
    assert all(value != "train_mean" for value in roles["utility_probe"].values())
    assert set(roles["feature_sets"]) == {
        "market_only",
        "original_macro_fundamentals",
        "synthetic_macro_fundamentals",
    }
    config["evaluation_roles"]["utility_probe"]["volatility"] = "train_mean"
    with pytest.raises(DownstreamBuildError, match="feature-dependent"):
        _evaluation_role_contract(
            config,
            pd.DataFrame(rows),
            {"volatility": "train_mean", "return": "train_mean"},
        )
    config["evaluation_roles"]["utility_probe"]["volatility"] = "volatility_persistence"
    with pytest.raises(DownstreamBuildError, match="feature-dependent"):
        _evaluation_role_contract(
            config,
            pd.DataFrame(rows),
            {"volatility": "train_mean", "return": "train_mean"},
        )


def test_historical_selection_hash_is_a_frozen_contract(tmp_path) -> None:
    selection = tmp_path / "model_selection_results.parquet"
    selection.write_bytes(b"frozen-selection")
    expected = sha256(selection.read_bytes()).hexdigest()
    _validate_historical_selection_hash(selection, expected)
    selection.write_bytes(b"changed-selection")
    with pytest.raises(DownstreamBuildError, match="hash changed"):
        _validate_historical_selection_hash(selection, expected)
