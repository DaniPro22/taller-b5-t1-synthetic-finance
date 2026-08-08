"""Point-in-time and sector-isolation tests for the original wide panel."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from synthfinance.data.panel_pipeline import (
    _fundamental_state_for_decisions,
    _git_ignores,
    _macro_state_for_decisions,
    build_original_panel_frame,
    panel_process_integrity,
)
from synthfinance.data.panel_registry import load_panel_registry


def _timestamps(values: list[str]) -> pd.Series:
    return pd.Series(pd.to_datetime(values, utc=True))


def _calendar() -> pd.DataFrame:
    dates = [date(2020, month, 10) for month in range(1, 5)]
    closes = _timestamps([f"2020-{month:02d}-10 21:00:00Z" for month in range(1, 5)])
    return pd.DataFrame(
        {
            "session_date": dates,
            "market_open": closes - pd.Timedelta(hours=6, minutes=30),
            "market_close": closes,
            "decision_timestamp": closes + pd.Timedelta(seconds=1),
            "calendar": "US_EQUITY_XNYS_XNAS",
            "split": "train",
        }
    )


def _targets(calendar: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ticker": "AAA",
            "decision_date": calendar["session_date"],
            "decision_timestamp": calendar["decision_timestamp"],
            "split": "train",
            "horizon_sessions": 20,
            "target_start_date": calendar["session_date"],
            "target_end_date": calendar["session_date"],
            "future_realized_volatility_20d": 0.2,
            "future_total_return_20d": 0.1,
            "target_is_valid": [True, True, True, False],
            "target_invalid_reason": ["", "", "", "incomplete_future_horizon"],
            "max_target_market_timestamp": calendar["market_close"],
        }
    )


def _prices(calendar: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ticker": "AAA",
            "cik": "0000000001",
            "sector": "Energy",
            "role": "target",
            "date": pd.to_datetime(calendar["session_date"], utc=True),
            "open": 10.0,
            "high": 11.0,
            "low": 9.0,
            "close": 10.5,
            "volume": 100,
            "adjOpen": 10.0,
            "adjHigh": 11.0,
            "adjLow": 9.0,
            "adjClose": 10.5,
            "adjVolume": 100,
            "divCash": 0.0,
            "splitFactor": 1.0,
        }
    )


def _macro(series_id: str, scope: str, values: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "series_id": series_id,
            "sector_scope": scope,
            "available_at_ts": _timestamps(["2020-01-05T20:00:00Z", "2020-02-05T20:00:00Z"]),
            "value": values,
            "reference_end": [date(2019, 12, 31), date(2020, 1, 31)],
            "native_frequency": "monthly",
            "availability_precision": "date_only",
            "source": "fixture",
            "raw_hash": ["a", "b"],
        }
    )


def _fundamentals() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ticker": "AAA",
            "cik": pd.Series(["0000000001"] * 4, dtype="string"),
            "sector": "Energy",
            "feature_id": "assets",
            "available_at_ts": _timestamps(
                [
                    "2020-01-05T20:00:00Z",
                    "2020-02-05T20:00:00Z",
                    "2020-03-05T20:00:00Z",
                    "2020-04-05T20:00:00Z",
                ]
            ),
            "period_end": pd.to_datetime(["2019-09-30", "2019-12-31", "2019-09-30", "2019-12-31"]),
            "version_number": [1, 1, 2, 2],
            "accession_number": ["a1", "b1", "a2", "b2"],
            "value": [10.0, 20.0, 11.0, 21.0],
            "unit": "USD",
            "feature_type": "stock",
            "form": ["10-Q", "10-K", "10-Q/A", "10-K/A"],
            "is_amendment": [False, False, True, True],
            "is_restatement": [False, False, True, True],
            "is_initial_publication": [True, True, False, False],
            "is_reliable": True,
            "availability_precision": "exact_timestamp",
            "source": "fixture_sec",
        }
    )


def test_fundamental_asof_prefers_latest_period_before_latest_version() -> None:
    calendar = _calendar()
    decisions = calendar[["session_date", "decision_timestamp"]].rename(
        columns={"session_date": "decision_date"}
    )

    state = _fundamental_state_for_decisions(decisions, _fundamentals())

    assert state["value"].tolist() == [10.0, 20.0, 20.0, 21.0]
    assert state["period_end"].dt.date.tolist() == [
        date(2019, 9, 30),
        date(2019, 12, 31),
        date(2019, 12, 31),
        date(2019, 12, 31),
    ]
    assert state["event_flag"].tolist() == [1, 1, 1, 1]
    assert (state["available_at_ts"] <= state["decision_timestamp"]).all()


def test_event_flags_are_pulses_not_persistent_state() -> None:
    calendar = _calendar()
    decisions = calendar[["session_date", "decision_timestamp"]].rename(
        columns={"session_date": "decision_date"}
    )

    macro = _macro_state_for_decisions(decisions, _macro("global_x", "global", [1.0, 2.0]))

    assert macro["value"].tolist() == [1.0, 2.0, 2.0, 2.0]
    assert macro["event_flag"].tolist() == [1, 1, 0, 0]
    assert macro["staleness_calendar_days"].tolist() == [5, 5, 34, 65]


def test_wide_panel_has_sector_masks_roles_and_no_pit_leakage() -> None:
    calendar = _calendar()
    registry = load_panel_registry()
    panel, dictionary, gates = build_original_panel_frame(
        registry=registry,
        macro_groups={
            "global": _macro("global_x", "global", [1.0, 2.0]),
            "Energy": _macro("energy_x", "Energy", [3.0, 4.0]),
            "Utilities": _macro("utilities_x", "Utilities", [5.0, 6.0]),
        },
        fundamentals=_fundamentals(),
        market_prices=_prices(calendar),
        calendar=calendar,
        targets=_targets(calendar),
        enforce_cardinality=False,
    )

    assert len(panel) == 4
    assert str(panel["cik"].dtype) == "string"
    assert panel["macro_global_x__applicable_mask"].eq(1).all()
    assert panel["macro_energy_x__applicable_mask"].eq(1).all()
    assert panel["macro_utilities_x__applicable_mask"].eq(0).all()
    assert panel["macro_utilities_x__observed_mask"].eq(0).all()
    assert panel["macro_utilities_x__value"].isna().all()
    assert panel["fundamental_assets__observed_mask"].eq(1).all()
    assert gates["pit_violations"] == 0
    assert gates["sector_contamination"] == 0
    roles = {item["column"]: (item["role"], item["trainable"]) for item in dictionary["columns"]}
    assert roles["future_realized_volatility_20d"] == ("label", False)
    assert roles["price__adjClose"] == ("trace_only", False)
    assert roles["macro_global_x__value"] == ("feature", True)


def test_full_panel_outputs_are_ignored_by_git() -> None:
    root = Path("data/processed/panel/original")

    assert _git_ignores(root / "panel_original_asof.parquet")
    assert _git_ignores(root / "panel_original_quality.json")
    assert _git_ignores(root / "panel_original_manifest.json")
    assert _git_ignores(root / "panel_original_column_dictionary.json")


def test_computed_panel_gates_detect_imputation_and_uneventful_change() -> None:
    frame = pd.DataFrame(
        {
            "ticker": ["CVX", "CVX", "CVX"],
            "macro_x__value": [1.0, 2.0, 2.0],
            "macro_x__observed_mask": [1, 1, 0],
            "macro_x__release_flag": [1, 0, 0],
        }
    )
    result = panel_process_integrity(frame)
    assert result["imputed_or_fabricated_values"] == 1
    assert result["changes_without_release_or_filing_event"] == 1
