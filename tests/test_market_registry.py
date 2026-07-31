"""Frozen Phase 5 market configuration tests."""

from __future__ import annotations

import subprocess

from synthfinance.data.market_registry import (
    load_market_source,
    load_market_targets,
    load_market_universe,
)


def test_frozen_market_universe_is_exactly_12_plus_3() -> None:
    universe = load_market_universe()
    assert len(universe.enabled_symbols) == 15
    assert len(universe.target_symbols) == 12
    assert {
        item.canonical_ticker for item in universe.enabled_symbols if item.role == "benchmark"
    } == {"XLE", "XLU", "SPY"}
    assert sum(item.sector == "Energy" for item in universe.target_symbols) == 6
    assert sum(item.sector == "Utilities" for item in universe.target_symbols) == 6


def test_ctra_alias_is_documentary_and_never_downloaded() -> None:
    ctra = next(
        item for item in load_market_universe().enabled_symbols if item.canonical_ticker == "CTRA"
    )
    assert ctra.source_symbol == "CTRA"
    assert ctra.alias_policy is not None
    assert ctra.alias_policy.documentary_alias == "COG"
    assert ctra.alias_policy.download_enabled_for_alias is False
    assert "COG" not in {item.source_symbol for item in load_market_universe().enabled_symbols}


def test_market_source_and_target_contracts_are_secret_safe() -> None:
    source = load_market_source()
    target = load_market_targets()
    assert source.authentication == "authorization_header"
    assert source.persist_raw_responses is False
    assert source.api_key_env == "TIINGO_API_KEY"
    assert target.price_field == "adjClose"
    assert target.horizon_sessions == 20
    assert target.center_returns is False
    assert target.dividend_policy["add_div_cash_to_return"] is False
    assert target.decision_delay_seconds_after_close > 0


def test_complete_outputs_are_ignored_by_git() -> None:
    paths = [
        "data/processed/market/native/market_prices_daily.parquet",
        "data/processed/market/native/market_corporate_actions.parquet",
        "data/processed/market/native/decision_calendar_nyse.parquet",
        "data/processed/market/targets/market_targets_20d.parquet",
        "data/processed/market/market_quality.json",
        "data/processed/market/market_manifest.json",
    ]
    for path in paths:
        assert subprocess.run(["git", "check-ignore", "--quiet", path], check=False).returncode == 0
