from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from synthfinance.downstream.contracts import (
    DownstreamContractError,
    DownstreamFeatureSchema,
    canonical_hash,
)
from synthfinance.downstream.pipeline import adapt_causal_synthetic_window


def _schema() -> DownstreamFeatureSchema:
    generated = tuple(f"macro_x{i}__scaled" for i in range(25))
    values = generated + tuple(f"market_x{i}__scaled" for i in range(3))
    contexts = tuple(f"context_{i}" for i in range(103))
    masks = tuple(item.replace("__scaled", "__generated_mask") for item in generated)
    names = values + contexts + masks
    return DownstreamFeatureSchema(
        "1", names, values, generated, masks, (), (), (), (), (), (), canonical_hash(names)
    )


def test_adapter_substitutes_25_preserves_three_returns_and_sample_identity() -> None:
    schema = _schema()
    original = np.zeros((60, 156), dtype=np.float32)
    original[:, 25:28] = 7.0
    generated = np.ones((60, 25), dtype=np.float32)
    timestamp = pd.Timestamp("2020-01-02T21:00:01Z")
    output = adapt_causal_synthetic_window(
        original_values=original,
        generated_values=generated,
        schema=schema,
        metadata={
            "mode": "causal_nowcast",
            "sample_id": 4,
            "generation_as_of_timestamp": timestamp,
            "max_available_at_used": timestamp,
        },
        decision_timestamp=timestamp,
    )
    assert np.all(output[:, :25] == 1)
    assert np.all(output[:, 25:28] == 7)
    assert np.all(output[:, -25:] == 1)


def test_adapter_rejects_bridge_and_future_generation() -> None:
    schema = _schema()
    values = np.zeros((60, 156), dtype=np.float32)
    generated = np.zeros((60, 25), dtype=np.float32)
    decision = pd.Timestamp("2020-01-02T21:00:01Z")
    with pytest.raises(DownstreamContractError):
        adapt_causal_synthetic_window(
            original_values=values,
            generated_values=generated,
            schema=schema,
            metadata={
                "mode": "bridge_reconstruction",
                "generation_as_of_timestamp": decision,
                "max_available_at_used": decision,
            },
            decision_timestamp=decision,
        )
    with pytest.raises(DownstreamContractError):
        adapt_causal_synthetic_window(
            original_values=values,
            generated_values=generated,
            schema=schema,
            metadata={
                "mode": "causal_nowcast",
                "generation_as_of_timestamp": decision + pd.Timedelta(days=1),
                "max_available_at_used": decision,
            },
            decision_timestamp=decision,
        )
