"""Tiingo EOD ingestion with header authentication and secret-safe lineage."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv

from synthfinance.data.market_registry import MarketSourceConfig, MarketSymbol, MarketUniverse


class MarketIngestError(RuntimeError):
    """Raised when Tiingo cannot provide a valid frozen-universe response."""


@dataclass(frozen=True)
class MarketBatch:
    symbol: MarketSymbol
    metadata: dict[str, Any]
    prices: pd.DataFrame
    download_timestamp: pd.Timestamp
    response_sha256: str
    lineage: dict[str, Any]


def load_tiingo_api_key() -> str | None:
    load_dotenv()
    value = os.getenv("TIINGO_API_KEY", "").strip()
    return value or None


def _safe_error(body: bytes, *, api_key: str) -> str:
    text = body.decode("utf-8", errors="replace")[:500]
    text = text.replace(api_key, "[redacted]")
    for marker in ("api_key", "token"):
        text = text.replace(marker, f"[redacted_{marker}]")
    return text


def _request_json(
    url: str,
    *,
    api_key: str,
    config: MarketSourceConfig,
) -> tuple[Any, bytes]:
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Token {api_key}", "Accept": "application/json"},
    )
    for attempt in range(config.max_retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=config.timeout_seconds) as response:
                body = response.read()
                return json.loads(body.decode("utf-8")), body
        except urllib.error.HTTPError as exc:
            body = exc.read()
            if exc.code not in {429, 500, 502, 503, 504} or attempt == config.max_retries:
                raise MarketIngestError(
                    f"Tiingo HTTP {exc.code}: {_safe_error(body, api_key=api_key)}"
                ) from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            if attempt == config.max_retries:
                raise MarketIngestError(f"Tiingo request failed: {type(exc).__name__}") from exc
        time.sleep(config.retry_backoff_seconds * (2**attempt))
    raise MarketIngestError("Tiingo retry loop exhausted")


def _prices_url(
    config: MarketSourceConfig,
    symbol: str,
    start: date,
    end: date,
) -> str:
    params = urllib.parse.urlencode(
        {
            "startDate": start.isoformat(),
            "endDate": end.isoformat(),
            "format": config.format,
            "resampleFreq": config.resample_frequency,
        }
    )
    return f"{config.base_url.rstrip('/')}/{urllib.parse.quote(symbol)}/prices?{params}"


def _normalize_prices(
    records: Any,
    *,
    symbol: MarketSymbol,
    start: date,
    end: date,
    config: MarketSourceConfig,
    download_timestamp: pd.Timestamp,
    response_sha256: str,
) -> pd.DataFrame:
    if not isinstance(records, list) or not records:
        raise MarketIngestError(f"{symbol.source_symbol}: Tiingo returned no price rows")
    frame = pd.DataFrame(records)
    missing = sorted(set(config.required_price_fields) - set(frame.columns))
    if missing:
        raise MarketIngestError(f"{symbol.source_symbol}: missing Tiingo fields {missing}")
    frame = frame.loc[:, list(config.required_price_fields)].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="raise", utc=True)
    frame = frame.loc[frame["date"].dt.date.between(start, end)].copy()
    if frame.empty or frame["date"].dt.date.max() > end:
        raise MarketIngestError(f"{symbol.source_symbol}: cutoff policy failed")
    numeric = [name for name in config.required_price_fields if name != "date"]
    for name in numeric:
        frame[name] = pd.to_numeric(frame[name], errors="coerce")
    lineage = json.dumps(
        {
            "source": config.source_id,
            "endpoint": f"/tiingo/daily/{symbol.source_symbol}/prices",
            "parameters": {
                "startDate": start.isoformat(),
                "endDate": end.isoformat(),
                "format": config.format,
                "resampleFreq": config.resample_frequency,
            },
            "authentication": "authorization_header",
            "response_sha256": response_sha256,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    frame.insert(0, "ticker", symbol.canonical_ticker)
    frame.insert(1, "source_symbol", symbol.source_symbol)
    frame.insert(2, "cik", symbol.cik)
    frame.insert(3, "sector", symbol.sector)
    frame.insert(4, "role", symbol.role)
    frame.insert(5, "exchange", symbol.exchange)
    frame.insert(6, "calendar", symbol.calendar)
    frame["download_timestamp"] = download_timestamp
    frame["source"] = config.source_id
    frame["lineage"] = lineage
    return frame.sort_values("date", kind="stable").reset_index(drop=True)


def fetch_market_history(
    universe: MarketUniverse,
    config: MarketSourceConfig,
    *,
    api_key: str,
) -> dict[str, MarketBatch]:
    """Fetch metadata and the complete approved interval for all enabled symbols."""

    batches: dict[str, MarketBatch] = {}
    for symbol in universe.enabled_symbols:
        metadata_url = f"{config.base_url.rstrip('/')}/{urllib.parse.quote(symbol.source_symbol)}"
        metadata, _ = _request_json(metadata_url, api_key=api_key, config=config)
        if not isinstance(metadata, dict) or metadata.get("ticker") != symbol.source_symbol:
            raise MarketIngestError(f"{symbol.source_symbol}: metadata identity mismatch")
        records, raw = _request_json(
            _prices_url(config, symbol.source_symbol, universe.period_start, universe.period_end),
            api_key=api_key,
            config=config,
        )
        downloaded = pd.Timestamp.now(tz="UTC")
        response_hash = sha256(raw).hexdigest()
        prices = _normalize_prices(
            records,
            symbol=symbol,
            start=universe.period_start,
            end=universe.period_end,
            config=config,
            download_timestamp=downloaded,
            response_sha256=response_hash,
        )
        batches[symbol.canonical_ticker] = MarketBatch(
            symbol=symbol,
            metadata=metadata,
            prices=prices,
            download_timestamp=downloaded,
            response_sha256=response_hash,
            lineage=json.loads(prices["lineage"].iloc[0]),
        )
    return batches


def load_market_fixture(
    path: Path, universe: MarketUniverse, config: MarketSourceConfig
) -> dict[str, MarketBatch]:
    """Load a small credential-free fixture using the same normalizer."""

    payload = json.loads(path.read_text(encoding="utf-8"))
    batches: dict[str, MarketBatch] = {}
    downloaded = pd.Timestamp("2026-01-24T00:00:00Z")
    for symbol in universe.enabled_symbols:
        item = payload.get("symbols", {}).get(symbol.canonical_ticker)
        if not isinstance(item, dict):
            raise MarketIngestError(f"fixture omits {symbol.canonical_ticker}")
        raw = json.dumps(item["prices"], sort_keys=True).encode()
        digest = sha256(raw).hexdigest()
        frame = _normalize_prices(
            item["prices"],
            symbol=symbol,
            start=universe.period_start,
            end=universe.period_end,
            config=config,
            download_timestamp=downloaded,
            response_sha256=digest,
        )
        batches[symbol.canonical_ticker] = MarketBatch(
            symbol=symbol,
            metadata=item.get("metadata", {"ticker": symbol.source_symbol}),
            prices=frame,
            download_timestamp=downloaded,
            response_sha256=digest,
            lineage=json.loads(frame["lineage"].iloc[0]),
        )
    return batches
