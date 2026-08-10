"""Credential-free Tiingo EOD parsing and security tests."""

from __future__ import annotations

from datetime import date

import pandas as pd

from synthfinance.data.market_ingest import _normalize_prices, _safe_error
from synthfinance.data.market_registry import load_market_source, load_market_universe


def _row(
    day: str, *, adjusted: float = 100.0, dividend: float = 0.0, split: float = 1.0
) -> dict[str, object]:
    return {
        "date": f"{day}T00:00:00.000Z",
        "open": 100.0,
        "high": 101.0,
        "low": 99.0,
        "close": 100.0,
        "volume": 1000,
        "adjOpen": adjusted,
        "adjHigh": adjusted + 1,
        "adjLow": adjusted - 1,
        "adjClose": adjusted,
        "adjVolume": 1000,
        "divCash": dividend,
        "splitFactor": split,
    }


def test_tiingo_schema_preserves_actions_and_applies_cutoff() -> None:
    symbol = load_market_universe().enabled_symbols[0]
    frame = _normalize_prices(
        [_row("2026-01-23", dividend=1.25, split=2.0), _row("2026-01-26")],
        symbol=symbol,
        start=date(2010, 1, 1),
        end=date(2026, 1, 23),
        config=load_market_source(),
        download_timestamp=pd.Timestamp("2026-01-24T00:00:00Z"),
        response_sha256="a" * 64,
    )
    assert len(frame) == 1
    assert frame.iloc[0]["divCash"] == 1.25
    assert frame.iloc[0]["splitFactor"] == 2.0
    assert str(frame["date"].dtype) == "datetime64[ns, UTC]"
    assert frame["date"].dt.date.max() == date(2026, 1, 23)


def test_error_body_redacts_api_key() -> None:
    secret = "not-a-real-secret-value"
    rendered = _safe_error(f"failure token={secret}".encode(), api_key=secret)
    assert secret not in rendered
    assert "[redacted]" in rendered
