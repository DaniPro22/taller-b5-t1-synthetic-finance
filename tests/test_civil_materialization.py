from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from synthfinance.data.civil_materialization import (
    CivilMaterializedBatch,
    build_civil_window_index,
    civil_index_semantic_hash,
)
from synthfinance.models.materialization import align_market_to_civil


def test_civil_index_freezes_365_days_stride_28_and_split_boundaries(tmp_path: Path) -> None:
    split = tmp_path / "splits.yaml"
    split.write_text(
        "\n".join(
            [
                "train_start: 2018-01-01",
                "train_end: 2019-12-31",
                "validation_start: 2020-01-01",
                "validation_end: 2021-12-31",
                "test_start: 2022-01-01",
                "test_end: 2023-12-31",
                "embargo_sessions: 2",
            ]
        ),
        encoding="utf-8",
    )
    calendar = pd.DataFrame({"session_date": pd.date_range("2018-01-01", "2023-12-31", freq="B")})
    index = build_civil_window_index(
        tickers=pd.DataFrame({"ticker": ["AAA"], "sector": ["Energy"]}),
        split_config_path=split,
        decision_calendar=calendar,
        start_date=date(2018, 1, 1),
        end_date=date(2023, 12, 31),
        input_hash="a" * 64,
        config_hash="b" * 64,
    )
    assert index["lookback_days"].eq(365).all()
    assert index["stride_days"].eq(28).all()
    assert (
        (pd.to_datetime(index["end_date"]) - pd.to_datetime(index["start_date"])).dt.days == 364
    ).all()
    for row in index.itertuples(index=False):
        if row.split == "train":
            assert row.end_date <= date(2019, 12, 31)
        elif row.split == "validation":
            assert row.start_date >= date(2020, 1, 3)
            assert row.end_date <= date(2021, 12, 31)
        else:
            assert row.start_date >= date(2022, 1, 5)
    rebuilt = build_civil_window_index(
        tickers=pd.DataFrame({"ticker": ["AAA"], "sector": ["Energy"]}),
        split_config_path=split,
        decision_calendar=calendar,
        start_date=date(2018, 1, 1),
        end_date=date(2023, 12, 31),
        input_hash="c" * 64,
        config_hash="d" * 64,
    )
    assert rebuilt["window_id"].equals(index["window_id"])
    assert not rebuilt["input_hash"].equals(index["input_hash"])
    assert not rebuilt["config_hash"].equals(index["config_hash"])
    assert civil_index_semantic_hash(rebuilt) == civil_index_semantic_hash(index)
    assert civil_index_semantic_hash(rebuilt.iloc[::-1]) == civil_index_semantic_hash(index)


def test_phase7_xnys_index_contract_remains_separate() -> None:
    old = yaml.safe_load(Path("configs/windows/common.yaml").read_text(encoding="utf-8"))
    new = yaml.safe_load(Path("configs/models/baseline.yaml").read_text(encoding="utf-8"))
    assert old["generative"] == {
        "filename": "generative_window_index.parquet",
        "lookback_sessions": 252,
        "stride": 20,
        "padding": "none",
        "require_target_valid": False,
    }
    assert new["window"]["lookback_days"] == 365
    assert new["window"]["stride_days"] == 28


def test_generation_mask_is_not_derived_from_conditioning_observed_mask(generator_batch) -> None:  # type: ignore[no-untyped-def]
    batch = replace(generator_batch, observed_mask=np.ones_like(generator_batch.observed_mask))
    anchors = np.zeros((2, 3, 25), dtype="int8")
    generation = np.ones((2, 3, 25), dtype="int8")
    context = CivilMaterializedBatch(
        batch=batch,
        anchor_mask=anchors,
        generation_mask=generation,
        market_new_observation_flag=np.zeros((2, 3, 3), dtype="int8"),
        aggregate_contexts=((), ()),
        point_anchors=(tuple(() for _ in range(25)), tuple(() for _ in range(25))),
    )
    assert context.conditioning_observed_mask.all()
    assert context.generation_mask.all()
    assert not np.array_equal(
        context.generation_mask, 1 - context.conditioning_observed_mask[:, :, :25]
    )


def test_market_asof_carry_is_known_but_not_a_new_weekend_return() -> None:
    civil = pd.Series(pd.date_range("2024-01-04T23:59:59Z", "2024-01-08T23:59:59Z", freq="D"))
    market = pd.DataFrame(
        {
            "decision_timestamp": pd.to_datetime(
                ["2024-01-04T21:00:00Z", "2024-01-05T21:00:00Z", "2024-01-08T21:00:00Z"]
            ),
            "return": [0.01, 0.02, -0.03],
            "return__observed_mask": [1, 1, 1],
        }
    )

    aligned = align_market_to_civil(
        market,
        civil,
        timestamp_column="decision_timestamp",
        value_column="return",
        observed_mask_column="return__observed_mask",
    )

    assert aligned["return__observed_mask"].tolist() == [1, 1, 1, 1, 1]
    assert aligned["market_new_observation_flag"].tolist() == [1, 1, 0, 0, 1]
    assert aligned["staleness_calendar_days"].tolist() == [0.0, 0.0, 1.0, 2.0, 0.0]
