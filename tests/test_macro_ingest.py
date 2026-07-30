"""Read-only, schema and credential-safety tests for Macro MVP adapters."""

from __future__ import annotations

import io
import json
from collections.abc import Callable, Mapping
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError

import pytest

import synthfinance.data.macro_ingest as ingest
from synthfinance.data.macro_ingest import (
    FRED_OBSERVATIONS_URL,
    FRED_SERIES_URL,
    FRED_VINTAGE_DATES_URL,
    EiaV2Adapter,
    FredVintageAdapter,
    MacroIngestError,
    UrlLibJsonTransport,
    load_source_credentials,
    parse_fred_observations,
)
from synthfinance.data.registry import load_macro_registry


class ScriptedTransport:
    """Delegate fake responses while retaining every request for assertions."""

    def __init__(
        self,
        handler: Callable[[str, Mapping[str, str | int]], Mapping[str, Any]],
    ) -> None:
        self.handler = handler
        self.calls: list[tuple[str, dict[str, str | int]]] = []

    def get_json(
        self,
        url: str,
        params: Mapping[str, str | int],
        *,
        timeout_seconds: float,
    ) -> Mapping[str, Any]:
        del timeout_seconds
        self.calls.append((url, dict(params)))
        return self.handler(url, params)


def _series_payload(code: str) -> dict[str, Any]:
    return {
        "seriess": [
            {
                "id": code,
                "title": "Fixture series",
                "frequency": "Weekly",
                "units": "Number",
                "seasonal_adjustment": "Seasonally Adjusted",
                "observation_start": "2000-01-01",
                "observation_end": "2024-12-31",
            }
        ]
    }


def _basic_fred_handler(
    url: str,
    params: Mapping[str, str | int],
) -> Mapping[str, Any]:
    code = str(params["series_id"])
    if url == FRED_SERIES_URL:
        return _series_payload(code)
    if url == FRED_VINTAGE_DATES_URL:
        return {
            "count": 3,
            "vintage_dates": ["2024-01-11", "2024-01-18", "2024-01-25"],
        }
    if url != FRED_OBSERVATIONS_URL:
        raise AssertionError(f"unexpected URL: {url}")
    output_type = int(params["output_type"])
    if output_type == 4:
        return {
            "output_type": 4,
            "count": 1,
            "observations": [
                {
                    "date": "2024-01-06",
                    "realtime_start": "2024-01-11",
                    "realtime_end": "2024-01-17",
                    "value": "200000",
                }
            ],
        }
    assert output_type == 2
    return {
        "output_type": 2,
        "count": 1,
        "observations": [
            {
                "date": "2024-01-06",
                f"{code}_20240111": "200000",
                f"{code}_20240118": "205000",
                f"{code}_20240125": "205000",
            }
        ],
    }


@pytest.mark.parametrize("output_type", [1, 4])
def test_parse_output_types_1_and_4(output_type: int) -> None:
    payload = {
        "output_type": output_type,
        "count": 1,
        "observations": [
            {
                "date": "2024-01-06",
                "realtime_start": "2024-01-11",
                "realtime_end": "2024-01-17",
                "value": "200000",
            }
        ],
    }

    rows = parse_fred_observations(payload, source_code="ICSA", output_type=output_type)

    assert rows == payload["observations"]


@pytest.mark.parametrize("output_type", [2, 3])
def test_parse_output_types_2_and_3_with_dynamic_vintage_keys(
    output_type: int,
) -> None:
    payload = {
        "output_type": output_type,
        "count": 1,
        "observations": [
            {
                "date": "2024-01-06",
                "ICSA_20240111": ".",
                "ICSA_20240118": "205000",
            }
        ],
    }

    rows = parse_fred_observations(payload, source_code="ICSA", output_type=output_type)

    assert rows == [
        {"date": "2024-01-06", "vintage_date": "2024-01-11", "value": "."},
        {
            "date": "2024-01-06",
            "vintage_date": "2024-01-18",
            "value": "205000",
        },
    ]


def test_fred_adapter_derives_initial_release_revision_and_hides_key() -> None:
    spec = load_macro_registry().by_id()["initial_jobless_claims"]
    transport = ScriptedTransport(_basic_fred_handler)

    batch = FredVintageAdapter(api_key="top-secret", transport=transport).fetch(
        spec,
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
        seed_lookback_days=0,
    )

    assert len(batch.records) == 2
    initial, revision = batch.records
    assert initial["is_initial_release"] is True
    assert initial["is_revision"] is False
    assert initial["previous_value"] is None
    assert revision["is_initial_release"] is False
    assert revision["is_revision"] is True
    assert revision["previous_value"] == "200000"
    assert revision["value"] == "205000"
    assert batch.request_metadata["vintage_batches"] == 1
    assert batch.request_metadata["snapshot_missing_values"] == 0
    assert "top-secret" not in repr(batch)
    assert "top-secret" not in json.dumps(batch.request_metadata)
    assert all(params["api_key"] == "top-secret" for _, params in transport.calls)
    assert all("api_key" not in str(value) for value in batch.request_metadata.values())


def test_fred_adapter_paginates_vintages_and_batches_below_limit() -> None:
    spec = load_macro_registry().by_id()["initial_jobless_claims"]
    first = date(2022, 1, 1)
    vintage_dates = [(first + timedelta(days=index)).isoformat() for index in range(1001)]

    def handler(
        url: str,
        params: Mapping[str, str | int],
    ) -> Mapping[str, Any]:
        if url == FRED_SERIES_URL:
            return _series_payload("ICSA")
        if url == FRED_VINTAGE_DATES_URL:
            offset = int(params["offset"])
            return {
                "count": len(vintage_dates),
                "vintage_dates": vintage_dates[offset : offset + 1000],
            }
        assert url == FRED_OBSERVATIONS_URL
        output_type = int(params["output_type"])
        if output_type == 4:
            return {
                "output_type": 4,
                "count": 1,
                "observations": [
                    {
                        "date": "2022-01-01",
                        "realtime_start": vintage_dates[0],
                        "realtime_end": vintage_dates[0],
                        "value": "1",
                    }
                ],
            }
        requested = str(params["vintage_dates"]).split(",")
        return {
            "output_type": 2,
            "count": 1,
            "observations": [
                {
                    "date": "2022-01-01",
                    **{f"ICSA_{value.replace('-', '')}": "1" for value in requested},
                }
            ],
        }

    transport = ScriptedTransport(handler)
    batch = FredVintageAdapter(
        api_key="secret",
        transport=transport,
        vintage_batch_size=200,
    ).fetch(
        spec,
        start=date(2022, 1, 1),
        end=date(2024, 12, 31),
        seed_lookback_days=0,
    )

    vintage_calls = [call for call in transport.calls if call[0] == FRED_VINTAGE_DATES_URL]
    snapshot_calls = [
        call
        for call in transport.calls
        if call[0] == FRED_OBSERVATIONS_URL and call[1].get("output_type") == 2
    ]
    assert len(vintage_calls) == 2
    assert len(snapshot_calls) == 6
    assert all(len(str(params["vintage_dates"]).split(",")) <= 200 for _, params in snapshot_calls)
    assert batch.request_metadata["vintage_pages"] == 2
    assert batch.request_metadata["vintage_batches"] == 6


def test_fred_adapter_rejects_missing_key_and_invalid_series() -> None:
    spec = load_macro_registry().by_id()["initial_jobless_claims"]
    with pytest.raises(MacroIngestError, match="FRED_API_KEY"):
        FredVintageAdapter(api_key=None).fetch(
            spec,
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
        )

    def invalid_series(
        url: str,
        params: Mapping[str, str | int],
    ) -> Mapping[str, Any]:
        del params
        assert url == FRED_SERIES_URL
        return {"seriess": []}

    with pytest.raises(MacroIngestError, match="did not validate"):
        FredVintageAdapter(
            api_key="secret",
            transport=ScriptedTransport(invalid_series),
        ).fetch(
            spec,
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
        )


def test_http_400_includes_official_body_without_exposing_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_http_error(
        request: object,
        timeout: float,
    ) -> None:
        del request, timeout
        body = io.BytesIO(
            json.dumps(
                {
                    "error_code": 400,
                    "error_message": "Bad Request. The series does not exist.",
                }
            ).encode()
        )
        raise HTTPError("redacted", 400, "Bad Request", {}, body)

    monkeypatch.setattr(ingest, "urlopen", raise_http_error)
    with pytest.raises(MacroIngestError) as captured:
        UrlLibJsonTransport().get_json(
            FRED_SERIES_URL,
            {"series_id": "BAD", "api_key": "top-secret", "file_type": "json"},
            timeout_seconds=1,
        )

    message = str(captured.value)
    assert "The series does not exist" in message
    assert "error_code=400" in message
    assert "top-secret" not in message


def test_transport_retries_transient_network_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    class Response:
        status = 200

        def __enter__(self) -> Response:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return b'{"ok": true}'

    def flaky(request: object, timeout: float) -> Response:
        nonlocal calls
        del request, timeout
        calls += 1
        if calls == 1:
            raise URLError("temporary")
        return Response()

    monkeypatch.setattr(ingest, "urlopen", flaky)
    monkeypatch.setattr(ingest.time, "sleep", lambda _: None)

    payload = UrlLibJsonTransport().get_json(
        FRED_SERIES_URL,
        {"series_id": "ICSA", "api_key": "secret"},
        timeout_seconds=1,
    )

    assert payload == {"ok": True}
    assert calls == 2


def test_eia_adapter_paginates_and_uses_frozen_endpoint_facets() -> None:
    spec = load_macro_registry().by_id()["working_natural_gas_storage"]

    def handler(url: str, params: Mapping[str, str | int]) -> Mapping[str, Any]:
        if url.endswith("/natural-gas/stor/wkly/"):
            return {
                "response": {
                    "frequency": [{"id": "weekly"}],
                    "data": {"value": []},
                    "facets": [
                        {"id": "duoarea"},
                        {"id": "product"},
                        {"id": "process"},
                        {"id": "series"},
                    ],
                }
            }
        assert url.endswith("/natural-gas/stor/wkly/data/")
        offset = int(params["offset"])
        rows = [
            {
                "period": "2024-01-05",
                "duoarea": "R48",
                "product": "EPG0",
                "process": "SWO",
                "series": "NW2_EPG0_SWO_R48_BCF",
                "value": "100",
            },
            {
                "period": "2024-01-12",
                "duoarea": "R48",
                "product": "EPG0",
                "process": "SWO",
                "series": "NW2_EPG0_SWO_R48_BCF",
                "value": "101",
            },
            {
                "period": "2024-01-19",
                "duoarea": "R48",
                "product": "EPG0",
                "process": "SWO",
                "series": "NW2_EPG0_SWO_R48_BCF",
                "value": "102",
            },
        ]
        return {"response": {"total": "3", "data": rows[offset : offset + 2]}}

    transport = ScriptedTransport(handler)
    batch = EiaV2Adapter(api_key="secret", transport=transport, page_size=2).fetch(
        spec,
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
    )

    assert len(batch.records) == 3
    assert batch.request_metadata["pages"] == 2
    assert batch.request_metadata["response_total"] == 3
    assert batch.request_metadata["data_endpoint"].endswith("/v2/natural-gas/stor/wkly/data/")
    assert batch.request_metadata["params"]["facets[duoarea][]"] == "R48"
    assert "secret" not in json.dumps(batch.request_metadata)
    data_calls = [call for call in transport.calls if call[0].endswith("/data/")]
    assert [call[1]["offset"] for call in data_calls] == [0, 2]
    assert all(call[1]["length"] == 2 for call in data_calls)


def test_fred_latest_mode_reuses_validated_client_without_vintage_grid() -> None:
    spec = load_macro_registry().by_id()["initial_jobless_claims"]

    def handler(url: str, params: Mapping[str, str | int]) -> Mapping[str, Any]:
        if url == FRED_SERIES_URL:
            return _series_payload("ICSA")
        assert url == FRED_OBSERVATIONS_URL
        assert params["output_type"] == 1
        return {
            "count": 1,
            "observations": [
                {
                    "date": "2024-01-06",
                    "realtime_start": "2026-07-30",
                    "realtime_end": "2026-07-30",
                    "value": "202000",
                }
            ],
        }

    transport = ScriptedTransport(handler)
    batch = FredVintageAdapter(api_key="secret", transport=transport).fetch_latest(
        spec,
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
    )

    assert len(batch.records) == 1
    assert batch.request_metadata["vintage_policy"] == "release_aware_latest_vintage"
    assert all(call[0] != FRED_VINTAGE_DATES_URL for call in transport.calls)
    assert "secret" not in json.dumps(batch.request_metadata)


def test_credentials_use_process_environment_over_dotenv(tmp_path: Path) -> None:
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text(
        "FRED_API_KEY=dotenv-secret\nEIA_API_KEY=eia-secret\n",
        encoding="utf-8",
    )

    credentials = load_source_credentials(
        environment={"FRED_API_KEY": "process-secret"},
        dotenv_path=dotenv_path,
    )

    assert credentials.fred_api_key == "process-secret"
    assert credentials.eia_api_key == "eia-secret"
    assert "secret" not in repr(credentials)
