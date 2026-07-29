"""Read-only source adapters for Macro MVP observations."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import dotenv_values

from synthfinance.data.registry import MacroFeatureSpec, MacroRegistry, SourceKind
from synthfinance.settings import PROJECT_ROOT

FRED_OBSERVATIONS_URL = "https://api.stlouisfed.org/fred/series/observations"
EIA_API_ROOT = "https://api.eia.gov/v2"


class MacroIngestError(RuntimeError):
    """Raised when a source request or fixture cannot satisfy the raw contract."""


class JsonTransport(Protocol):
    """Injectable JSON transport so CI never needs network access."""

    def get_json(
        self,
        url: str,
        params: Mapping[str, str | int],
        *,
        timeout_seconds: float,
    ) -> Mapping[str, Any]:
        """Return a decoded JSON mapping."""


class UrlLibJsonTransport:
    """Minimal standard-library HTTPS transport with no on-disk cache."""

    user_agent = "synthfinance/0.1 macro-mvp"

    def get_json(
        self,
        url: str,
        params: Mapping[str, str | int],
        *,
        timeout_seconds: float,
    ) -> Mapping[str, Any]:
        request_url = f"{url}?{urlencode(params)}"
        request = Request(request_url, headers={"User-Agent": self.user_agent})
        try:
            with urlopen(request, timeout=timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, UnicodeError, json.JSONDecodeError) as exc:
            raise MacroIngestError(f"source request failed for {url}: {exc}") from exc
        if not isinstance(payload, dict):
            raise MacroIngestError(f"source returned a non-object JSON payload: {url}")
        return payload


@dataclass(frozen=True)
class SourceCredentials:
    """Secrets used only in memory and excluded from repr/manifests."""

    fred_api_key: str | None = field(default=None, repr=False)
    eia_api_key: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class RawMacroBatch:
    """Immutable raw records plus a deterministic content hash."""

    series_id: str
    source: str
    source_code: str
    source_dataset: str
    records: tuple[Mapping[str, Any], ...]
    request_metadata: Mapping[str, Any]
    raw_hash: str

    @classmethod
    def create(
        cls,
        *,
        series_id: str,
        source: str,
        source_code: str,
        source_dataset: str,
        records: Sequence[Mapping[str, Any]],
        request_metadata: Mapping[str, Any],
    ) -> RawMacroBatch:
        normalized_records = tuple(dict(record) for record in records)
        canonical = json.dumps(
            {
                "series_id": series_id,
                "source": source,
                "source_code": source_code,
                "source_dataset": source_dataset,
                "records": normalized_records,
            },
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        )
        return cls(
            series_id=series_id,
            source=source,
            source_code=source_code,
            source_dataset=source_dataset,
            records=normalized_records,
            request_metadata=dict(request_metadata),
            raw_hash=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        )


def load_source_credentials(
    *,
    environment: Mapping[str, str] | None = None,
    dotenv_path: Path = PROJECT_ROOT / ".env",
) -> SourceCredentials:
    """Resolve credentials from process env over local .env without serializing them."""

    dotenv_environment: dict[str, str] = {}
    if dotenv_path.is_file():
        dotenv_environment = {
            key: value for key, value in dotenv_values(dotenv_path).items() if value is not None
        }
    process_environment = dict(os.environ if environment is None else environment)
    combined = {**dotenv_environment, **process_environment}

    def optional_secret(name: str) -> str | None:
        value = combined.get(name, "").strip()
        return value or None

    return SourceCredentials(
        fred_api_key=optional_secret("FRED_API_KEY"),
        eia_api_key=optional_secret("EIA_API_KEY"),
    )


class FredVintageAdapter:
    """Fetch ALFRED new/revised observations with explicit real-time dates."""

    source_kind = SourceKind.FRED_ALFRED

    def __init__(
        self,
        *,
        api_key: str | None,
        transport: JsonTransport | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key
        self._transport = transport or UrlLibJsonTransport()
        self._timeout_seconds = timeout_seconds

    def fetch(
        self,
        spec: MacroFeatureSpec,
        *,
        start: date,
        end: date,
        seed_lookback_days: int = 730,
    ) -> RawMacroBatch:
        if spec.source is not self.source_kind or not spec.enabled or not spec.source_code:
            raise MacroIngestError(f"FRED adapter cannot consume registry entry {spec.series_id}")
        if not self._api_key:
            raise MacroIngestError("FRED_API_KEY is required for enabled ALFRED series")
        observation_start = start - timedelta(days=seed_lookback_days)
        public_params: dict[str, str | int] = {
            "series_id": spec.source_code,
            "file_type": "json",
            "output_type": 3,
            "realtime_start": "1776-07-04",
            "realtime_end": end.isoformat(),
            "observation_start": observation_start.isoformat(),
            "observation_end": end.isoformat(),
            "limit": 100000,
            "sort_order": "asc",
        }
        private_params = {**public_params, "api_key": self._api_key}
        payload = self._transport.get_json(
            FRED_OBSERVATIONS_URL,
            private_params,
            timeout_seconds=self._timeout_seconds,
        )
        records = payload.get("observations")
        if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
            raise MacroIngestError(
                f"ALFRED response for {spec.series_id} lacks an observations list"
            )
        count = payload.get("count", len(records))
        if not isinstance(count, int) or count > len(records):
            raise MacroIngestError(
                f"ALFRED response for {spec.series_id} is truncated: "
                f"count={count}, received={len(records)}"
            )
        return RawMacroBatch.create(
            series_id=spec.series_id,
            source="FRED_ALFRED",
            source_code=spec.source_code,
            source_dataset="fred/series/observations output_type=3",
            records=records,
            request_metadata={
                "endpoint": FRED_OBSERVATIONS_URL,
                "params": public_params,
                "response_count": count,
            },
        )


class EiaV2Adapter:
    """Fetch EIA API v2 rows only when release timestamps are explicitly available."""

    source_kind = SourceKind.EIA

    def __init__(
        self,
        *,
        api_key: str | None,
        transport: JsonTransport | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key
        self._transport = transport or UrlLibJsonTransport()
        self._timeout_seconds = timeout_seconds

    def fetch(
        self,
        spec: MacroFeatureSpec,
        *,
        start: date,
        end: date,
        seed_lookback_days: int = 730,
    ) -> RawMacroBatch:
        del seed_lookback_days
        if spec.source is not self.source_kind or not spec.enabled or not spec.source_code:
            raise MacroIngestError(f"EIA adapter cannot consume registry entry {spec.series_id}")
        if not self._api_key:
            raise MacroIngestError("EIA_API_KEY is required for enabled EIA series")
        route = spec.source_code.lstrip("/")
        endpoint = f"{EIA_API_ROOT}/{route}"
        public_params: dict[str, str | int] = {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "offset": 0,
            "length": 5000,
        }
        payload = self._transport.get_json(
            endpoint,
            {**public_params, "api_key": self._api_key},
            timeout_seconds=self._timeout_seconds,
        )
        response = payload.get("response")
        records = response.get("data") if isinstance(response, dict) else None
        if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
            raise MacroIngestError(f"EIA response for {spec.series_id} lacks response.data")
        missing_release = [row for row in records if not row.get("release_at_ts")]
        if missing_release:
            raise MacroIngestError(
                f"EIA response for {spec.series_id} has {len(missing_release)} rows without "
                "release_at_ts; PIT normalization is forbidden"
            )
        return RawMacroBatch.create(
            series_id=spec.series_id,
            source="EIA",
            source_code=spec.source_code,
            source_dataset=f"EIA API v2 {route}",
            records=records,
            request_metadata={
                "endpoint": endpoint,
                "params": public_params,
                "response_count": len(records),
            },
        )


def load_fixture_batches(path: Path, registry: MacroRegistry) -> dict[str, RawMacroBatch]:
    """Load deterministic raw fixtures without network or secrets."""

    if not path.is_file():
        raise MacroIngestError(f"macro fixture does not exist: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise MacroIngestError(f"cannot read macro fixture {path}: {exc}") from exc
    series_payload = payload.get("series") if isinstance(payload, dict) else None
    if not isinstance(series_payload, dict):
        raise MacroIngestError("macro fixture root must contain a 'series' object")

    specs = registry.by_id()
    unknown = sorted(set(series_payload).difference(specs))
    if unknown:
        raise MacroIngestError(f"macro fixture contains unknown series: {unknown}")

    batches: dict[str, RawMacroBatch] = {}
    for series_id, item in series_payload.items():
        if not isinstance(item, dict) or not isinstance(item.get("records"), list):
            raise MacroIngestError(f"fixture series {series_id} must contain a records list")
        spec = specs[series_id]
        if not spec.enabled or not spec.source_code:
            raise MacroIngestError(f"fixture cannot activate blocked series: {series_id}")
        batches[series_id] = RawMacroBatch.create(
            series_id=series_id,
            source=spec.source.value,
            source_code=spec.source_code,
            source_dataset=str(item.get("source_dataset", "offline_fixture")),
            records=item["records"],
            request_metadata={"fixture": path.name},
        )
    return batches


def fetch_enabled_batches(
    registry: MacroRegistry,
    *,
    credentials: SourceCredentials,
    start: date,
    end: date,
    allow_partial: bool,
    transport: JsonTransport | None = None,
) -> tuple[dict[str, RawMacroBatch], dict[str, str]]:
    """Fetch enabled entries while retaining every failure in an audit mapping."""

    adapters = {
        SourceKind.FRED_ALFRED: FredVintageAdapter(
            api_key=credentials.fred_api_key,
            transport=transport,
        ),
        SourceKind.EIA: EiaV2Adapter(
            api_key=credentials.eia_api_key,
            transport=transport,
        ),
    }
    batches: dict[str, RawMacroBatch] = {}
    failures: dict[str, str] = {}
    for spec in registry.enabled_entries:
        adapter = adapters.get(spec.source)
        if adapter is None:
            failures[spec.series_id] = f"no adapter implemented for source={spec.source.value}"
            continue
        try:
            batches[spec.series_id] = adapter.fetch(spec, start=start, end=end)
        except MacroIngestError as exc:
            failures[spec.series_id] = str(exc)
    if failures and not allow_partial:
        rendered = "; ".join(f"{series_id}: {reason}" for series_id, reason in failures.items())
        raise MacroIngestError(f"enabled Macro MVP series failed: {rendered}")
    return batches, failures
