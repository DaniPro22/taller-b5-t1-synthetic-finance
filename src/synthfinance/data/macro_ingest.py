"""Read-only source adapters for Macro MVP observations."""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import dotenv_values

from synthfinance.data.registry import MacroFeatureSpec, MacroRegistry, SourceKind
from synthfinance.data.schemas import NativeFrequency
from synthfinance.settings import PROJECT_ROOT

FRED_API_ROOT = "https://api.stlouisfed.org/fred"
FRED_SERIES_URL = f"{FRED_API_ROOT}/series"
FRED_VINTAGE_DATES_URL = f"{FRED_API_ROOT}/series/vintagedates"
FRED_OBSERVATIONS_URL = f"{FRED_API_ROOT}/series/observations"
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
    retryable_statuses = frozenset({429, 500, 502, 503, 504})
    max_retries = 2

    def get_json(
        self,
        url: str,
        params: Mapping[str, str | int],
        *,
        timeout_seconds: float,
    ) -> Mapping[str, Any]:
        request = Request(
            f"{url}?{urlencode(params)}",
            headers={"User-Agent": self.user_agent},
        )
        for attempt in range(self.max_retries + 1):
            try:
                with urlopen(request, timeout=timeout_seconds) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                if not isinstance(payload, dict):
                    raise MacroIngestError(f"source returned a non-object JSON payload: {url}")
                return payload
            except HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                if exc.code in self.retryable_statuses and attempt < self.max_retries:
                    time.sleep(0.5 * (2**attempt))
                    continue
                message = _safe_http_error_message(body, params.get("api_key"))
                raise MacroIngestError(
                    f"source request failed for {url}: HTTP {exc.code}: {message}"
                ) from exc
            except (URLError, TimeoutError) as exc:
                if attempt < self.max_retries:
                    time.sleep(0.5 * (2**attempt))
                    continue
                raise MacroIngestError(f"source request failed for {url}: {exc}") from exc
            except (UnicodeError, json.JSONDecodeError) as exc:
                raise MacroIngestError(f"source returned invalid JSON for {url}: {exc}") from exc
        raise AssertionError("retry loop must return or raise")


def _safe_http_error_message(body: str, secret: object) -> str:
    """Extract the official error while redacting the credential defensively."""

    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        message = body.strip()[:400]
    else:
        if isinstance(payload, dict):
            code = payload.get("error_code")
            detail = str(payload.get("error_message", "")).strip()
            message = f"error_code={code}; {detail}"[:400]
        else:
            message = str(payload)[:400]
    if isinstance(secret, str) and secret:
        message = message.replace(secret, "[REDACTED]")
    return message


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
                "request_metadata": request_metadata,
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
    """Fetch ALFRED snapshots by explicit vintage and derive release events."""

    source_kind = SourceKind.FRED_ALFRED
    vintage_page_size = 1000
    observation_page_size = 10000
    default_vintage_batch_size = 100

    def __init__(
        self,
        *,
        api_key: str | None,
        transport: JsonTransport | None = None,
        timeout_seconds: float = 30.0,
        vintage_batch_size: int = default_vintage_batch_size,
    ) -> None:
        if not 1 <= vintage_batch_size < 1000:
            raise ValueError("vintage_batch_size must be between 1 and 999")
        self._api_key = api_key
        self._transport = transport or UrlLibJsonTransport()
        self._timeout_seconds = timeout_seconds
        self._vintage_batch_size = vintage_batch_size

    def _request(
        self,
        url: str,
        public_params: Mapping[str, str | int],
    ) -> Mapping[str, Any]:
        assert self._api_key is not None
        return self._transport.get_json(
            url,
            {**public_params, "api_key": self._api_key, "file_type": "json"},
            timeout_seconds=self._timeout_seconds,
        )

    def _validate_series(self, spec: MacroFeatureSpec) -> Mapping[str, Any]:
        assert spec.source_code is not None
        payload = self._request(FRED_SERIES_URL, {"series_id": spec.source_code})
        rows = payload.get("seriess")
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            raise MacroIngestError(f"fred/series did not validate series_id={spec.source_code!r}")
        if rows[0].get("id") != spec.source_code:
            raise MacroIngestError(
                f"fred/series returned a different series_id for {spec.series_id}"
            )
        return rows[0]

    def _fetch_vintage_dates(
        self,
        spec: MacroFeatureSpec,
        *,
        realtime_start: date,
        realtime_end: date,
    ) -> tuple[list[str], int]:
        assert spec.source_code is not None
        dates: list[str] = []
        offset = 0
        pages = 0
        expected_count: int | None = None
        while True:
            params: dict[str, str | int] = {
                "series_id": spec.source_code,
                "realtime_start": realtime_start.isoformat(),
                "realtime_end": realtime_end.isoformat(),
                "limit": self.vintage_page_size,
                "offset": offset,
                "sort_order": "asc",
            }
            payload = self._request(FRED_VINTAGE_DATES_URL, params)
            raw_dates = payload.get("vintage_dates")
            count = payload.get("count")
            if (
                not isinstance(raw_dates, list)
                or any(not isinstance(value, str) for value in raw_dates)
                or not isinstance(count, int)
            ):
                raise MacroIngestError(
                    f"fred/series/vintagedates returned an invalid schema for {spec.series_id}"
                )
            pages += 1
            expected_count = count
            dates.extend(raw_dates)
            if len(dates) >= count:
                break
            if not raw_dates:
                raise MacroIngestError(
                    f"fred/series/vintagedates pagination stalled for {spec.series_id}"
                )
            offset += len(raw_dates)
        unique_dates = sorted(set(dates))
        if expected_count != len(dates) or len(unique_dates) != len(dates):
            raise MacroIngestError(
                f"fred/series/vintagedates count or uniqueness mismatch for {spec.series_id}"
            )
        for value in unique_dates:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise MacroIngestError(
                    f"invalid vintage date for {spec.series_id}: {value!r}"
                ) from exc
        return unique_dates, pages

    def _fetch_observation_pages(
        self,
        spec: MacroFeatureSpec,
        *,
        output_type: int,
        observation_start: date,
        observation_end: date,
        realtime_start: date | None = None,
        realtime_end: date | None = None,
        vintage_dates: Sequence[str] = (),
    ) -> tuple[list[dict[str, Any]], int]:
        assert spec.source_code is not None
        rows: list[dict[str, Any]] = []
        offset = 0
        pages = 0
        while True:
            params: dict[str, str | int] = {
                "series_id": spec.source_code,
                "output_type": output_type,
                "observation_start": observation_start.isoformat(),
                "observation_end": observation_end.isoformat(),
                "limit": self.observation_page_size,
                "offset": offset,
                "sort_order": "asc",
            }
            if realtime_start is not None:
                params["realtime_start"] = realtime_start.isoformat()
            if realtime_end is not None:
                params["realtime_end"] = realtime_end.isoformat()
            if vintage_dates:
                params["vintage_dates"] = ",".join(vintage_dates)
            payload = self._request(FRED_OBSERVATIONS_URL, params)
            parsed = parse_fred_observations(
                payload,
                source_code=spec.source_code,
                output_type=output_type,
            )
            count = payload.get("count")
            if not isinstance(count, int):
                raise MacroIngestError(
                    f"fred/series/observations lacks integer count for {spec.series_id}"
                )
            pages += 1
            rows.extend(parsed)
            response_rows = payload.get("observations")
            assert isinstance(response_rows, list)
            if offset + len(response_rows) >= count:
                break
            if not response_rows:
                raise MacroIngestError(
                    f"fred/series/observations pagination stalled for {spec.series_id}"
                )
            offset += len(response_rows)
        return rows, pages

    def _derive_release_events(
        self,
        snapshots: Sequence[Mapping[str, Any]],
        initial_releases: Sequence[Mapping[str, Any]],
    ) -> tuple[list[dict[str, Any]], int]:
        initial_by_date = {
            str(row["date"]): str(row["realtime_start"])
            for row in initial_releases
            if row.get("value") not in {None, "", "."}
        }
        ordered = sorted(
            snapshots,
            key=lambda row: (str(row["date"]), str(row["vintage_date"])),
        )
        seen: dict[tuple[str, str], str] = {}
        grouped: dict[str, list[Mapping[str, Any]]] = {}
        missing_values = 0
        for row in ordered:
            observation_date = str(row["date"])
            vintage_date = str(row["vintage_date"])
            raw_value = row.get("value")
            if raw_value in {None, "", "."}:
                missing_values += 1
                continue
            key = (observation_date, vintage_date)
            value_text = str(raw_value)
            previous_at_key = seen.get(key)
            if previous_at_key is not None and previous_at_key != value_text:
                raise MacroIngestError(f"conflicting duplicate ALFRED snapshot for {key}")
            seen[key] = value_text
            grouped.setdefault(observation_date, []).append(row)

        events: list[dict[str, Any]] = []
        for observation_date, rows in sorted(grouped.items()):
            previous_decimal: Decimal | None = None
            previous_text: str | None = None
            for row in rows:
                value_text = str(row["value"])
                try:
                    value_decimal = Decimal(value_text)
                except InvalidOperation as exc:
                    raise MacroIngestError(
                        f"non-numeric ALFRED snapshot for {observation_date}: {value_text!r}"
                    ) from exc
                if previous_decimal is not None and value_decimal == previous_decimal:
                    continue
                vintage_date = str(row["vintage_date"])
                is_initial = initial_by_date.get(observation_date) == vintage_date
                events.append(
                    {
                        "date": observation_date,
                        "vintage_date": vintage_date,
                        "realtime_start": vintage_date,
                        "realtime_end": vintage_date,
                        "value": value_text,
                        "previous_value": previous_text,
                        "is_initial_release": is_initial,
                        "is_revision": not is_initial,
                    }
                )
                previous_decimal = value_decimal
                previous_text = value_text
        return events, missing_values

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
        metadata = self._validate_series(spec)
        vintage_dates, vintage_pages = self._fetch_vintage_dates(
            spec,
            realtime_start=observation_start,
            realtime_end=end,
        )
        if not vintage_dates:
            raise MacroIngestError(
                f"fred/series/vintagedates returned no history for {spec.series_id}"
            )
        initial_releases, initial_pages = self._fetch_observation_pages(
            spec,
            output_type=4,
            observation_start=observation_start,
            observation_end=end,
            realtime_start=observation_start,
            realtime_end=end,
        )
        snapshots: list[dict[str, Any]] = []
        snapshot_pages = 0
        batches = [
            vintage_dates[index : index + self._vintage_batch_size]
            for index in range(0, len(vintage_dates), self._vintage_batch_size)
        ]
        for vintage_batch in batches:
            batch_snapshots, pages = self._fetch_observation_pages(
                spec,
                output_type=2,
                observation_start=observation_start,
                observation_end=end,
                vintage_dates=vintage_batch,
            )
            snapshots.extend(batch_snapshots)
            snapshot_pages += pages
        records, missing_values = self._derive_release_events(
            snapshots,
            initial_releases,
        )
        if not records:
            raise MacroIngestError(
                f"ALFRED snapshots contain no numeric release events for {spec.series_id}"
            )
        return RawMacroBatch.create(
            series_id=spec.series_id,
            source="FRED_ALFRED",
            source_code=spec.source_code,
            source_dataset="fred/series/vintagedates + observations output_type=2/4",
            records=records,
            request_metadata={
                "adapter": "fred_alfred_vintages_v2",
                "series_endpoint": FRED_SERIES_URL,
                "vintage_endpoint": FRED_VINTAGE_DATES_URL,
                "observations_endpoint": FRED_OBSERVATIONS_URL,
                "series_metadata": {
                    key: metadata.get(key)
                    for key in (
                        "id",
                        "title",
                        "frequency",
                        "units",
                        "seasonal_adjustment",
                        "observation_start",
                        "observation_end",
                    )
                },
                "observation_start": observation_start.isoformat(),
                "observation_end": end.isoformat(),
                "vintage_count": len(vintage_dates),
                "vintage_pages": vintage_pages,
                "vintage_first": vintage_dates[0],
                "vintage_last": vintage_dates[-1],
                "vintage_batch_size": self._vintage_batch_size,
                "vintage_batches": len(batches),
                "initial_release_pages": initial_pages,
                "snapshot_pages": snapshot_pages,
                "snapshot_count": len(snapshots),
                "snapshot_missing_values": missing_values,
                "release_event_count": len(records),
            },
        )

    def fetch_latest(
        self,
        spec: MacroFeatureSpec,
        *,
        start: date,
        end: date,
    ) -> RawMacroBatch:
        """Fetch the current official history without reconstructing ALFRED vintages."""

        if spec.source is not self.source_kind or not spec.enabled or not spec.source_code:
            raise MacroIngestError(f"FRED adapter cannot consume registry entry {spec.series_id}")
        if spec.vintage_policy != "release_aware_latest_vintage":
            raise MacroIngestError(
                f"FRED latest adapter cannot consume vintage_policy={spec.vintage_policy}"
            )
        if not self._api_key:
            raise MacroIngestError("FRED_API_KEY is required for enabled FRED series")
        metadata = self._validate_series(spec)
        records, pages = self._fetch_observation_pages(
            spec,
            output_type=1,
            observation_start=start,
            observation_end=end,
        )
        if not records:
            raise MacroIngestError(
                f"fred/series/observations returned no history for {spec.series_id}"
            )
        return RawMacroBatch.create(
            series_id=spec.series_id,
            source="FRED",
            source_code=spec.source_code,
            source_dataset="fred/series + observations output_type=1 latest vintage",
            records=records,
            request_metadata={
                "adapter": "fred_release_aware_latest_vintage_v1",
                "series_endpoint": FRED_SERIES_URL,
                "observations_endpoint": FRED_OBSERVATIONS_URL,
                "series_metadata": {
                    key: metadata.get(key)
                    for key in (
                        "id",
                        "title",
                        "frequency",
                        "units",
                        "seasonal_adjustment",
                        "observation_start",
                        "observation_end",
                    )
                },
                "observation_start": start.isoformat(),
                "observation_end": end.isoformat(),
                "observation_pages": pages,
                "observation_count": len(records),
                "output_type": 1,
                "vintage_policy": spec.vintage_policy,
            },
        )


def parse_fred_observations(
    payload: Mapping[str, Any],
    *,
    source_code: str,
    output_type: int,
) -> list[dict[str, Any]]:
    """Parse the real JSON schemas returned by FRED output types 1 through 4."""

    reported_type = payload.get("output_type")
    if reported_type is not None and reported_type != output_type:
        raise MacroIngestError(
            f"FRED reported output_type={reported_type!r}; expected {output_type}"
        )
    observations = payload.get("observations")
    if not isinstance(observations, list) or any(not isinstance(row, dict) for row in observations):
        raise MacroIngestError("FRED response lacks a valid observations list")

    if output_type in {1, 4}:
        required = {"date", "value", "realtime_start", "realtime_end"}
        parsed: list[dict[str, Any]] = []
        for row in observations:
            missing = required.difference(row)
            if missing:
                raise MacroIngestError(
                    f"FRED output_type={output_type} row lacks fields: {sorted(missing)}"
                )
            parsed.append({key: row[key] for key in required})
        return parsed

    if output_type not in {2, 3}:
        raise MacroIngestError(f"unsupported FRED output_type={output_type}")
    prefix = f"{source_code}_"
    parsed = []
    for row in observations:
        observation_date = row.get("date")
        if not isinstance(observation_date, str):
            raise MacroIngestError(f"FRED output_type={output_type} row lacks observation date")
        dynamic_keys = [key for key in row if key.startswith(prefix)]
        if not dynamic_keys:
            raise MacroIngestError(f"FRED output_type={output_type} row lacks dynamic vintage keys")
        for key in dynamic_keys:
            compact_date = key.removeprefix(prefix)
            if len(compact_date) != 8 or not compact_date.isdigit():
                raise MacroIngestError(f"invalid FRED dynamic vintage key: {key!r}")
            vintage_date = f"{compact_date[:4]}-{compact_date[4:6]}-{compact_date[6:]}"
            try:
                date.fromisoformat(vintage_date)
            except ValueError as exc:
                raise MacroIngestError(
                    f"invalid FRED vintage date encoded by key: {key!r}"
                ) from exc
            parsed.append(
                {
                    "date": observation_date,
                    "vintage_date": vintage_date,
                    "value": row[key],
                }
            )
    return parsed


class EiaV2Adapter:
    """Configuration-driven EIA API v2 adapter with validated pagination."""

    source_kind = SourceKind.EIA
    default_page_size = 5000

    def __init__(
        self,
        *,
        api_key: str | None,
        transport: JsonTransport | None = None,
        timeout_seconds: float = 30.0,
        page_size: int = default_page_size,
    ) -> None:
        if not 1 <= page_size <= 5000:
            raise ValueError("page_size must be between 1 and 5000")
        self._api_key = api_key
        self._transport = transport or UrlLibJsonTransport()
        self._timeout_seconds = timeout_seconds
        self._page_size = page_size

    def _request(
        self,
        url: str,
        public_params: Mapping[str, str | int],
    ) -> Mapping[str, Any]:
        assert self._api_key is not None
        return self._transport.get_json(
            url,
            {**public_params, "api_key": self._api_key},
            timeout_seconds=self._timeout_seconds,
        )

    @staticmethod
    def _period(value: date, frequency: NativeFrequency) -> str:
        if frequency is NativeFrequency.WEEKLY:
            return value.isoformat()
        if frequency is NativeFrequency.MONTHLY:
            return value.strftime("%Y-%m")
        if frequency is NativeFrequency.QUARTERLY:
            return f"{value.year}-Q{((value.month - 1) // 3) + 1}"
        raise MacroIngestError(f"EIA native daily data is outside the Macro MVP: {frequency}")

    @staticmethod
    def _validate_metadata(
        spec: MacroFeatureSpec,
        payload: Mapping[str, Any],
    ) -> None:
        response = payload.get("response")
        if not isinstance(response, dict):
            raise MacroIngestError(f"EIA metadata for {spec.series_id} lacks response")
        frequencies = response.get("frequency")
        frequency_ids = (
            {row.get("id") for row in frequencies if isinstance(row, dict)}
            if isinstance(frequencies, list)
            else set()
        )
        if spec.native_frequency.value not in frequency_ids:
            raise MacroIngestError(
                f"EIA metadata for {spec.series_id} does not allow "
                f"frequency={spec.native_frequency.value}"
            )
        data_fields = response.get("data")
        if not isinstance(data_fields, dict) or spec.source_data_field not in data_fields:
            raise MacroIngestError(
                f"EIA metadata for {spec.series_id} lacks data field {spec.source_data_field!r}"
            )
        facets = response.get("facets")
        facet_ids = (
            {row.get("id") for row in facets if isinstance(row, dict)}
            if isinstance(facets, list)
            else set()
        )
        missing_facets = sorted(set(spec.source_facets).difference(facet_ids))
        if missing_facets:
            raise MacroIngestError(
                f"EIA metadata for {spec.series_id} lacks facets: {missing_facets}"
            )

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
        if not spec.source_endpoint:
            raise MacroIngestError(f"EIA registry entry lacks endpoint: {spec.series_id}")
        route = spec.source_endpoint.strip("/")
        metadata_endpoint = f"{EIA_API_ROOT}/{route}/"
        data_endpoint = f"{metadata_endpoint}data/"
        metadata = self._request(metadata_endpoint, {})
        self._validate_metadata(spec, metadata)
        base_params: dict[str, str | int] = {
            "frequency": spec.native_frequency.value,
            "data[0]": spec.source_data_field,
            "start": self._period(start, spec.native_frequency),
            "end": self._period(end, spec.native_frequency),
            "sort[0][column]": "period",
            "sort[0][direction]": "asc",
        }
        for facet, value in sorted(spec.source_facets.items()):
            base_params[f"facets[{facet}][]"] = value

        records: list[dict[str, Any]] = []
        offset = 0
        pages = 0
        expected_total: int | None = None
        while True:
            page_params = {
                **base_params,
                "offset": offset,
                "length": self._page_size,
            }
            payload = self._request(data_endpoint, page_params)
            response = payload.get("response")
            page = response.get("data") if isinstance(response, dict) else None
            raw_total = response.get("total") if isinstance(response, dict) else None
            if not isinstance(page, list) or any(not isinstance(row, dict) for row in page):
                raise MacroIngestError(f"EIA response for {spec.series_id} lacks response.data")
            try:
                total = int(raw_total)
            except (TypeError, ValueError) as exc:
                raise MacroIngestError(
                    f"EIA response for {spec.series_id} lacks integer-compatible total"
                ) from exc
            if expected_total is None:
                expected_total = total
            elif total != expected_total:
                raise MacroIngestError(
                    f"EIA pagination total changed for {spec.series_id}: "
                    f"{expected_total} -> {total}"
                )
            pages += 1
            records.extend(dict(row) for row in page)
            if len(records) >= total:
                break
            if not page:
                raise MacroIngestError(f"EIA pagination stalled for {spec.series_id}")
            offset += len(page)
        if expected_total != len(records):
            raise MacroIngestError(
                f"EIA pagination count mismatch for {spec.series_id}: "
                f"expected {expected_total}, got {len(records)}"
            )
        if not records:
            raise MacroIngestError(f"EIA returned no rows for {spec.series_id}")
        logical_keys = [
            (
                str(row.get("period")),
                *(str(row.get(facet)) for facet in sorted(spec.source_facets)),
            )
            for row in records
        ]
        if len(logical_keys) != len(set(logical_keys)):
            raise MacroIngestError(f"EIA returned duplicate logical rows for {spec.series_id}")
        return RawMacroBatch.create(
            series_id=spec.series_id,
            source="EIA",
            source_code=spec.source_code,
            source_dataset=f"EIA API v2 {route}",
            records=records,
            request_metadata={
                "adapter": "eia_api_v2_release_aware_latest_vintage_v1",
                "metadata_endpoint": metadata_endpoint,
                "data_endpoint": data_endpoint,
                "params": base_params,
                "page_size": self._page_size,
                "pages": pages,
                "response_total": expected_total,
                "response_count": len(records),
                "vintage_policy": spec.vintage_policy,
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
            if spec.source is SourceKind.FRED_ALFRED:
                assert isinstance(adapter, FredVintageAdapter)
                batches[spec.series_id] = adapter.fetch_latest(spec, start=start, end=end)
            else:
                batches[spec.series_id] = adapter.fetch(spec, start=start, end=end)
        except MacroIngestError as exc:
            failures[spec.series_id] = str(exc)
    if failures and not allow_partial:
        rendered = "; ".join(f"{series_id}: {reason}" for series_id, reason in failures.items())
        raise MacroIngestError(f"enabled Macro MVP series failed: {rendered}")
    return batches, failures
