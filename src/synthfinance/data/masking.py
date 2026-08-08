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


def validate_masked_benchmark_integrity(
    truth: pd.DataFrame,
    input_frame: pd.DataFrame,
    mask_frame: pd.DataFrame,
    *,
    schemes: list[str],
    neutral_value: float,
) -> dict[str, int]:
    """Compute and enforce truth separation and deterministic calendar masks."""

    if any("truth" in column or "return" in column for column in input_frame.columns):
        raise MaskBuildError("hidden truth entered the benchmark input schema")
    hidden_non_neutral = input_frame.loc[input_frame["observed_mask"].eq(0), "input_value"].ne(
        neutral_value
    )
    expected_truth = pd.concat([truth[["scaled_truth"]] for _ in schemes], ignore_index=True)[
        "scaled_truth"
    ]
    visible = input_frame["observed_mask"].eq(1)
    visible_value_mismatches = int(
        (
            input_frame.loc[visible, "input_value"].to_numpy(dtype=np.float32)
            != expected_truth.loc[visible].to_numpy(dtype=np.float32)
        ).sum()
    )
    calendar_mask_mismatches = 0
    for scheme in schemes:
        selector = mask_frame["mask_scheme"].eq(scheme)
        expected_mask = (
            _last_session_mask(truth, scheme) & truth["truth_available_mask"].eq(1)
        ).astype("int8")
        actual_mask = mask_frame.loc[selector, "observed_mask"].reset_index(drop=True)
        calendar_mask_mismatches += int(actual_mask.ne(expected_mask.reset_index(drop=True)).sum())
    result = {
        "hidden_non_neutral_values": int(hidden_non_neutral.sum()),
        "visible_value_mismatches": visible_value_mismatches,
        "calendar_mask_mismatches": calendar_mask_mismatches,
    }
    if any(result.values()):
        raise MaskBuildError(f"computed benchmark input gate failed: {result}")
    return result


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
    integrity = validate_masked_benchmark_integrity(
        truth,
        input_frame,
        mask_frame,
        schemes=schemes,
        neutral_value=neutral_value,
    )
    counts = (
        mask_frame.groupby(["mask_scheme", "split"], observed=True)["observed_mask"]
        .agg(rows="size", visible="sum")
        .reset_index()
    )
    counts["hidden"] = counts["rows"] - counts["visible"]
    quality = {
        "scalers": scaler_rows,
        "counts": counts.to_dict(orient="records"),
        **integrity,
    }
    return truth, input_frame, mask_frame, quality
