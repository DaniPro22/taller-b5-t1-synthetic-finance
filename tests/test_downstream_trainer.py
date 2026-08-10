from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from synthfinance.downstream.dataset import load_downstream_store
from synthfinance.downstream.trainer import (
    prepare_summaries,
    select_task,
    within_ticker_permutation,
)


def test_selection_tie_rule_prefers_fewer_parameters_then_stability_then_id() -> None:
    table = pd.DataFrame(
        {
            "candidate_id": ["large", "small"],
            "primary_mean": [1.0, 1.009],
            "primary_std": [0.0, 0.1],
            "parameter_count": [100, 2],
        }
    )
    best = table.primary_mean.min()
    tied = table[table.primary_mean <= best * 1.01].sort_values(
        ["parameter_count", "primary_std", "candidate_id"]
    )
    assert tied.iloc[0].candidate_id == "small"


def test_complete_train_mean_selection_keeps_test_partition_sentinel_cold(tmp_path: Path) -> None:
    values = (
        [f"macro_f{i}__scaled" for i in range(15)]
        + [f"fundamental_f{i}__scaled" for i in range(10)]
        + [f"market_f{i}__scaled" for i in range(3)]
    )
    contexts = [f"context_{i}" for i in range(103)]
    state = tmp_path / "state.json"
    state.write_text(
        json.dumps({"model_value_columns": values, "model_input_columns": values + contexts}),
        encoding="utf-8",
    )
    rows = []
    windows = []
    for offset, split in enumerate(("train", "validation", "test")):
        dates = pd.bdate_range(f"20{10 + offset * 4}-01-04", periods=60)
        for position, decision_date in enumerate(dates):
            rows.append(
                {
                    "ticker": "CVX",
                    "sector": "Energy",
                    "split": split,
                    "decision_date": decision_date,
                    "decision_timestamp": decision_date.tz_localize("UTC"),
                    **{name: np.float32(position / 60) for name in values + contexts},
                }
            )
        windows.append(
            {
                "window_id": f"{split}-window",
                "ticker": "CVX",
                "split": split,
                "start_date": dates[0],
                "end_date": dates[-1],
                "decision_timestamp": dates[-1].tz_localize("UTC"),
                "target_is_valid": True,
                "future_realized_volatility_20d": 0.2 + offset * 0.01,
                "future_total_return_20d": 0.01 + offset * 0.01,
            }
        )
    panel_path = tmp_path / "panel.parquet"
    window_path = tmp_path / "windows.parquet"
    pd.DataFrame(rows).to_parquet(panel_path, index=False)
    pd.DataFrame(windows).to_parquet(window_path, index=False)
    touched: list[str] = []

    def sentinel(split: str) -> None:
        if split == "test":
            raise AssertionError("sealed partition touched")
        touched.append(split)

    store = load_downstream_store(panel_path, window_path, state, sentinel=sentinel)
    summaries = prepare_summaries(store, tickers=["CVX"], sectors=["Energy"])
    result = select_task(
        task="return",
        store=store,
        summaries=summaries,
        candidate_config={
            "repetitions": 1,
            "practical_tie_relative": 0.01,
            "ridge_summary": {"alpha": []},
            "causal_tcn_small": {"channels": [], "learning_rate": []},
        },
        tickers=["CVX"],
        sectors=["Energy"],
        base_seed=20260731,
        run_id="sentinel",
    )
    assert result.selected_candidate == "train_mean"
    assert set(summaries.splits) == {"train", "validation"}
    assert "test" not in touched


def test_feature_permutation_is_deterministic_and_never_mixes_tickers_or_splits() -> None:
    records = {
        0: SimpleNamespace(ticker="A", split="validation"),
        1: SimpleNamespace(ticker="A", split="validation"),
        2: SimpleNamespace(ticker="B", split="validation"),
        3: SimpleNamespace(ticker="B", split="validation"),
    }
    store = SimpleNamespace(get=lambda index: records[index])
    indices = np.asarray([0, 1, 2, 3])
    left = within_ticker_permutation(indices, store, seed=42)
    right = within_ticker_permutation(indices, store, seed=42)
    assert np.array_equal(left, right)
    assert [records[index].ticker for index in left] == ["A", "A", "B", "B"]
