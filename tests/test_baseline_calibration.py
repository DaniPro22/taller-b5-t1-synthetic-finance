from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from synthfinance.models.baseline.calibration import (
    MIN_PREDICTIVE_SCALE,
    _calibrate_fallback,
    _robust_stats,
    calibrate_official_events,
    gaussian_nll,
    predictive_scale,
)


def _macro() -> pd.DataFrame:
    rows = []
    for when, value in [("2017-01-07", 100.0), ("2018-01-07", 120.0), ("2020-01-07", 150.0)]:
        rows.append(
            {
                "series_id": "initial_jobless_claims",
                "reference_start": pd.Timestamp(when).date(),
                "reference_end": pd.Timestamp(when).date(),
                "available_at_ts": pd.Timestamp(when, tz="UTC"),
                "raw_hash": when,
                "sector_scope": "global",
                "value": value,
            }
        )
    return pd.DataFrame([*rows, rows[0]])


def _empty_fundamentals() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "ticker",
            "cik",
            "feature_id",
            "period_start",
            "period_end",
            "available_at_ts",
            "accession_number",
            "version_number",
            "sector",
            "value",
        ]
    )


def test_calibration_deduplicates_official_events_and_validation_only_selects_noise() -> None:
    state = {
        "parameters": [
            {
                "ticker": None,
                "feature_id": "initial_jobless_claims",
                "semantic_transform": "log1p",
                "median": 0.0,
                "scale": 1.0,
            }
        ]
    }
    result = calibrate_official_events(
        _macro(),
        _empty_fundamentals(),
        state,
        train_end=date(2018, 12, 31),
        validation_start=date(2019, 1, 1),
        validation_end=date(2021, 12, 31),
        noise_grid=(0.5, 1.0, 2.0),
    )
    assert result.deduplicated_event_count == 3
    assert result.train_event_count == 2
    assert result.validation_event_count == 1
    assert result.selected_noise_multiplier in result.noise_grid
    assert result.selected_noise_multiplier == max(result.noise_grid)
    assert "selected_noise_multiplier_at_upper_grid_boundary" in result.warnings
    assert result.criterion == "normalized_gaussian_nll_on_next_official_event"
    diagnostic = result.validation_diagnostics[0]
    assert diagnostic["event_count"] == 1
    assert diagnostic["macro_contribution"] + diagnostic["fundamental_contribution"] == (
        pytest.approx(diagnostic["nll_total_normalized"])
    )
    assert sum(
        item["contribution"] for item in diagnostic["constraint_type_contributions"].values()
    ) == pytest.approx(diagnostic["nll_total_normalized"])
    event = result.validation_event_diagnostics[0]
    assert event["predictive_scale_before_multiplier"] == pytest.approx(
        predictive_scale(event["innovation_scale_daily"], event["horizon_calendar_days"], 1.0)
    )
    assert event["predictive_scale_final"] == pytest.approx(
        max(
            event["predictive_scale_before_multiplier"] * result.selected_noise_multiplier,
            MIN_PREDICTIVE_SCALE,
        )
    )
    assert event["previous_period_end"] < event["period_end"]
    assert result.validation_nll_distribution["all"]["sum"] == pytest.approx(
        event["nll_contribution"]
    )
    assert result.tie_break == "lowest_multiplier"


def test_sector_and_global_fallbacks_pool_only_within_ticker_changes() -> None:
    frame = pd.DataFrame(
        [
            {
                "ticker": ticker,
                "feature_id": "assets",
                "domain": "fundamentals",
                "period_end": pd.Timestamp(period).date(),
                "available_at_ts": pd.Timestamp(period, tz="UTC"),
                "model_value": value,
            }
            for ticker, points in {
                "AAA": [("2017-03-31", 1.0), ("2017-06-30", 2.0), ("2017-09-30", 4.0)],
                "BBB": [("2017-03-31", 8.0), ("2017-06-30", 9.0), ("2017-09-30", 13.0)],
            }.items()
            for period, value in points
        ]
    )

    result = _calibrate_fallback(frame, "sector:Energy:assets", "sector")

    assert result.event_count == 6
    assert result.innovation_scale > 0.0
    assert result.constant_feature is False


def test_zero_mad_with_real_changes_is_not_classified_as_constant() -> None:
    center, scale, constant, fallback = _robust_stats(
        np.asarray([0.0, 0.0, 0.0, 0.01, -0.02], dtype="float64")
    )

    assert center == 0.0
    assert scale > 0.0
    assert constant is False
    assert fallback == "nonzero_residual_mad"


def test_only_exact_zero_dispersion_is_constant() -> None:
    _, scale, constant, fallback = _robust_stats(np.zeros(5, dtype="float64"))

    assert scale == 0.0
    assert constant is True
    assert fallback == "constant_zero_dispersion"


def test_gaussian_nll_contains_log_variance_and_has_known_interior_optimum() -> None:
    residual = 2.0
    base_scale = 1.0
    grid = (0.5, 1.0, 2.0, 4.0)
    scores = [float(gaussian_nll(residual, base_scale * multiplier)) for multiplier in grid]
    expected = 0.5 * (np.log(2.0 * np.pi) + np.log(4.0) + residual**2 / 4.0)

    assert scores[2] == pytest.approx(expected)
    assert grid[int(np.argmin(scores))] == 2.0
    assert scores[1] != pytest.approx(0.5 * (residual / base_scale) ** 2)
    assert float(gaussian_nll(residual, 2.0 * base_scale)) == pytest.approx(
        0.5
        * (
            np.log(2.0 * np.pi)
            + np.log((2.0 * base_scale) ** 2)
            + residual**2 / (2.0 * base_scale) ** 2
        )
    )


def test_predictive_scale_uses_sqrt_horizon_and_never_reaches_zero() -> None:
    assert predictive_scale(0.1, 25, 1.0) == pytest.approx(0.5)
    assert predictive_scale(0.1, 100, 1.0) == pytest.approx(1.0)
    assert predictive_scale(0.1, 25, 2.0) == pytest.approx(1.0)
    assert predictive_scale(0.0, 90, 1.0) == MIN_PREDICTIVE_SCALE
    with pytest.raises(ValueError, match="strictly positive"):
        gaussian_nll(1.0, 0.0)
