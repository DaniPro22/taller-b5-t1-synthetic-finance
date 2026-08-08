"""Deterministic calendar masking for the Phase 7 daily benchmark."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from synthfinance.data.splits import (
    ChronologicalSplitConfig,
    embargo_session_dates,
    split_for_date,
)
from synthfinance.data.transformations import TransformBuildError, fit_robust_scale, robust_scale


class MaskBuildError(RuntimeError):
    """Raised when hidden benchmark truth could leak into model inputs."""


def causal_log_returns(
    prices: pd.DataFrame,
    split_config: ChronologicalSplitConfig,
    *,
    value_column: str = "adjClose",
) -> pd.DataFrame:
    required = {"ticker", "date", value_column}
    if missing := sorted(required - set(prices)):
        raise MaskBuildError(f"market prices are missing columns: {missing}")
    result = prices[["ticker", "date", value_column]].copy()
    result["date"] = pd.to_datetime(result["date"], utc=True)
    result = result.sort_values(["ticker", "date"], kind="stable").reset_index(drop=True)
    values = pd.to_numeric(result[value_column], errors="coerce")
    if (values.dropna() <= 0).any() or (~np.isfinite(values.dropna())).any():
        raise MaskBuildError("adjClose must be positive and finite")
    result["split"] = [split_for_date(value.date(), split_config) for value in result["date"]]
    sessions = result["date"].dt.date.unique()
    embargoed = embargo_session_dates(sessions, split_config)
    result.loc[result["date"].dt.date.isin(embargoed), "split"] = "embargo"
    result = result.loc[result["split"].isin(["train", "validation", "test"])].copy()
    result["daily_log_return"] = (
        np.log(result[value_column]).groupby([result["ticker"], result["split"]], sort=False).diff()
    )
    result["truth_available_mask"] = result["daily_log_return"].notna().astype("int8")
    return result.drop(columns=[value_column])


def _last_session_mask(frame: pd.DataFrame, scheme: str) -> pd.Series:
    dates = pd.to_datetime(frame["date"], utc=True)
    naive = dates.dt.tz_localize(None)
    if scheme == "pseudo_weekly":
        period = naive.dt.to_period("W-FRI")
    elif scheme == "pseudo_monthly":
        period = naive.dt.to_period("M")
    elif scheme == "pseudo_quarterly":
        period = naive.dt.to_period("Q-DEC")
    else:
        raise MaskBuildError(f"unknown benchmark mask scheme: {scheme}")
    maximum = frame.groupby(["ticker", period], observed=True)["date"].transform("max")
    return frame["date"].eq(maximum)


def build_masked_benchmark_frames(
    prices: pd.DataFrame,
    split_config: ChronologicalSplitConfig,
    *,
    series: list[str],
    schemes: list[str],
    neutral_value: float,
    mad_scale: float = 1.4826,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    actual = sorted(prices["ticker"].astype(str).unique())
    if actual != sorted(series):
        raise MaskBuildError(f"benchmark series differ from registry: {actual}")
    truth = causal_log_returns(prices, split_config)
    truth["scaled_truth"] = np.nan
    scaler_rows: list[dict[str, Any]] = []
    for ticker in series:
        selector = truth["ticker"].eq(ticker)
        train = selector & truth["split"].eq("train") & truth["daily_log_return"].notna()
        try:
            state = fit_robust_scale(truth.loc[train, "daily_log_return"], mad_scale)
        except TransformBuildError as exc:
            raise MaskBuildError(str(exc)) from exc
        observed = selector & truth["daily_log_return"].notna()
        truth.loc[observed, "scaled_truth"] = robust_scale(
            truth.loc[observed, "daily_log_return"], state
        )
        scaler_rows.append({"ticker": ticker, **state.__dict__})
    truth["scaled_truth"] = truth["scaled_truth"].astype("float64")
    masks: list[pd.DataFrame] = []
    inputs: list[pd.DataFrame] = []
    for scheme in schemes:
        calendar_visible = _last_session_mask(truth, scheme)
        observed = calendar_visible & truth["truth_available_mask"].eq(1)
        mask = truth[["ticker", "date", "split", "truth_available_mask"]].copy()
        mask["mask_scheme"] = scheme
        mask["observed_mask"] = observed.astype("int8")
        masks.append(mask)
        model_input = mask[["ticker", "date", "split", "mask_scheme", "observed_mask"]].copy()
        model_input["input_value"] = truth["scaled_truth"].where(observed, neutral_value)
        model_input["input_value"] = (
            model_input["input_value"].fillna(neutral_value).astype("float32")
        )
        inputs.append(model_input)
    mask_frame = pd.concat(masks, ignore_index=True)
    input_frame = pd.concat(inputs, ignore_index=True)
    if any("truth" in column or "return" in column for column in input_frame.columns):
        raise MaskBuildError("hidden truth entered the benchmark input schema")
    hidden_non_neutral = input_frame.loc[input_frame["observed_mask"].eq(0), "input_value"].ne(
        neutral_value
    )
    if hidden_non_neutral.any():
        raise MaskBuildError("a hidden benchmark value is visible in model input")
    counts = (
        mask_frame.groupby(["mask_scheme", "split"], observed=True)["observed_mask"]
        .agg(rows="size", visible="sum")
        .reset_index()
    )
    counts["hidden"] = counts["rows"] - counts["visible"]
    quality = {
        "scalers": scaler_rows,
        "counts": counts.to_dict(orient="records"),
        "hidden_truth_in_input": False,
        "calendar_deterministic": True,
        "forward_fill": False,
        "interpolation": False,
    }
    return truth, input_frame, mask_frame, quality
