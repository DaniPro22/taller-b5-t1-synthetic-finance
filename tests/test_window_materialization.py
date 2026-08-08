"""Tests for deterministic, split-safe common materialization."""

from __future__ import annotations

import pandas as pd
import pytest

from synthfinance.models.contracts import CalendarId, GenerationMode, ModelContractError
from synthfinance.models.materialization import align_civil_to_market, materialize_windows
from synthfinance.models.validation import contract_fixture


def test_materialization_is_deterministic_and_preserves_feature_order() -> None:
    panel, index, source_hash = contract_fixture()
    first = materialize_windows(
        panel,
        index,
        source_manifest_hash=source_hash,
        calendar_id=CalendarId.XNYS,
        mode=GenerationMode.CAUSAL,
    )
    second = materialize_windows(
        panel,
        index,
        source_manifest_hash=source_hash,
        calendar_id=CalendarId.XNYS,
        mode=GenerationMode.CAUSAL,
    )
    assert first.content_hash() == second.content_hash()
    assert first.feature_names == second.feature_names


def test_materialization_interprets_phase7_canonical_row_order() -> None:
    panel, index, source_hash = contract_fixture()
    shuffled = panel.iloc[[3, 0, 5, 1, 4, 2]].reset_index(drop=True)
    batch = materialize_windows(
        shuffled,
        index,
        source_manifest_hash=source_hash,
        calendar_id=CalendarId.XNYS,
        mode=GenerationMode.CAUSAL,
    )
    assert batch.window_ids == ("fixture-window-0", "fixture-window-1")
    assert batch.timestamps[0, 0] < batch.timestamps[0, -1]


def test_materializer_rejects_split_crossing_and_test_fit() -> None:
    panel, index, source_hash = contract_fixture()
    panel.loc[2, "split"] = "validation"
    with pytest.raises(ModelContractError, match="cross chronological splits"):
        materialize_windows(
            panel,
            index.iloc[[0]],
            source_manifest_hash=source_hash,
            calendar_id=CalendarId.XNYS,
            mode=GenerationMode.CAUSAL,
        )
    panel, index, source_hash = contract_fixture()
    panel["split"] = "test"
    index["split"] = "test"
    with pytest.raises(ModelContractError, match="cannot load test"):
        materialize_windows(
            panel,
            index,
            source_manifest_hash=source_hash,
            calendar_id=CalendarId.XNYS,
            mode=GenerationMode.CAUSAL,
            for_fit=True,
        )


def test_materializer_validates_hash_and_requires_civil_timestamp() -> None:
    panel, index, source_hash = contract_fixture()
    with pytest.raises(ModelContractError, match="input hash"):
        materialize_windows(
            panel,
            index,
            source_manifest_hash="f" * 64,
            calendar_id=CalendarId.XNYS,
            mode=GenerationMode.CAUSAL,
        )
    with pytest.raises(ModelContractError, match="requires panel column timestamp"):
        materialize_windows(
            panel,
            index,
            source_manifest_hash=source_hash,
            calendar_id=CalendarId.CIVIL_DAILY,
            mode=GenerationMode.CAUSAL,
        )


def test_civil_to_market_alignment_is_backward_only() -> None:
    civil = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(["2025-01-01T23:00Z", "2025-01-02T23:00Z"]),
            "value": [1.0, 2.0],
        }
    )
    market = pd.Series(pd.to_datetime(["2025-01-02T21:00Z", "2025-01-03T21:00Z"]))
    aligned = align_civil_to_market(civil, market)
    assert aligned["value"].tolist() == [1.0, 2.0]
    assert (aligned["timestamp"] <= aligned["market_timestamp"]).all()
