"""Masked daily truth-separation and calendar rule tests."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from synthfinance.data.masking import (
    MaskBuildError,
    build_masked_benchmark_frames,
    causal_log_returns,
    validate_masked_benchmark_integrity,
)
from synthfinance.data.splits import load_split_config


def _prices() -> pd.DataFrame:
    dates = pd.bdate_range("2018-10-01", "2022-03-31", tz="UTC")
    frames = []
    for offset, ticker in enumerate(("AAA", "SPY")):
        frames.append(
            pd.DataFrame(
                {
                    "ticker": ticker,
                    "date": dates,
                    "adjClose": 100.0 + offset + np.arange(len(dates)) * 0.1,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def test_returns_are_causal_and_do_not_cross_split_boundaries() -> None:
    prices = _prices()
    truth = causal_log_returns(prices, load_split_config())

    first_in_split = truth.groupby(["ticker", "split"], observed=True).head(1)
    assert first_in_split["daily_log_return"].isna().all()
    assert truth.loc[truth["truth_available_mask"].eq(1), "daily_log_return"].notna().all()
    validation_first = truth.loc[truth["split"].eq("validation"), "date"].min()
    test_first = truth.loc[truth["split"].eq("test"), "date"].min()
    assert validation_first > pd.Timestamp("2019-01-20", tz="UTC")
    assert test_first > pd.Timestamp("2022-01-20", tz="UTC")
    assert len(prices) - len(truth) == 40 * prices["ticker"].nunique()


def test_weekly_monthly_quarterly_masks_hide_truth_from_inputs() -> None:
    truth, inputs, masks, quality = build_masked_benchmark_frames(
        _prices(),
        load_split_config(),
        series=["AAA", "SPY"],
        schemes=["pseudo_weekly", "pseudo_monthly", "pseudo_quarterly"],
        neutral_value=0.0,
    )

    assert len(inputs) == len(truth) * 3
    assert set(masks["mask_scheme"]) == {
        "pseudo_weekly",
        "pseudo_monthly",
        "pseudo_quarterly",
    }
    assert not any("truth" in column or "return" in column for column in inputs)
    assert inputs.loc[inputs["observed_mask"].eq(0), "input_value"].eq(0.0).all()
    assert quality["hidden_non_neutral_values"] == 0
    assert quality["visible_value_mismatches"] == 0
    assert quality["calendar_mask_mismatches"] == 0
    visible = masks.groupby("mask_scheme")["observed_mask"].sum()
    assert visible["pseudo_weekly"] > visible["pseudo_monthly"]
    assert visible["pseudo_monthly"] > visible["pseudo_quarterly"]

    corrupted = inputs.copy()
    hidden_index = corrupted.index[corrupted["observed_mask"].eq(0)][0]
    corrupted.loc[hidden_index, "input_value"] = 9.0
    with pytest.raises(MaskBuildError, match="hidden_non_neutral_values"):
        validate_masked_benchmark_integrity(
            truth,
            corrupted,
            masks,
            schemes=["pseudo_weekly", "pseudo_monthly", "pseudo_quarterly"],
            neutral_value=0.0,
        )
