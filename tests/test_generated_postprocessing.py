from __future__ import annotations

from pathlib import Path

import pandas as pd


def test_productive_smoke_preserves_sample_mode_split_and_masks() -> None:
    root = Path("data/processed/models/baseline/causal/generated_samples")
    if not root.exists():
        return
    path = next(root.rglob("samples.parquet"))
    frame = pd.read_parquet(path)
    assert {"sample_id", "sample_seed", "mode", "split", "ticker"} <= set(frame)
    assert {
        "conditioning_observed_mask",
        "applicable_mask",
        "anchor_mask",
        "generation_mask",
    } <= set(frame)
    assert frame["sample_id"].nunique() == 2
    assert frame["mode"].eq("causal_nowcast").all()
    assert not frame["feature_name"].str.startswith("market_").any()
