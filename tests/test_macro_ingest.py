"""Read-only and credential-safety tests for Macro MVP source adapters."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from synthfinance.data.macro_ingest import (
    EiaV2Adapter,
    FredVintageAdapter,
    MacroIngestError,
    load_fixture_batches,
    load_source_credentials,
)
from synthfinance.data.registry import SourceKind, load_macro_registry


class FakeTransport:
    """Record requests and return one fixed source payload."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload
        self.params: dict[str, str | int] = {}

    def get_json(
        self,
        url: str,
        params: dict[str, str | int],
        *,
        timeout_seconds: float,
    ) -> dict[str, Any]:
        del url, timeout_seconds
        self.params = dict(params)
        return self.payload


def test_fred_adapter_keeps_api_key_out_of_batch_metadata() -> None:
    spec = load_macro_registry().by_id()["initial_jobless_claims"]
    transport = FakeTransport(
        {
            "count": 1,
            "observations": [
                {
                    "date": "2024-01-06",
                    "realtime_start": "2024-01-11",
                    "realtime_end": "9999-12-31",
                    "value": "202000",
                }
            ],
        }
    )
    batch = FredVintageAdapter(api_key="top-secret", transport=transport).fetch(
        spec,
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
    )

    assert transport.params["api_key"] == "top-secret"
    assert "top-secret" not in repr(batch)
    assert "api_key" not in json.dumps(batch.request_metadata)
    assert batch.request_metadata["params"]["output_type"] == 3


def test_fred_adapter_rejects_missing_key_and_truncation() -> None:
    spec = load_macro_registry().by_id()["initial_jobless_claims"]
    with pytest.raises(MacroIngestError, match="FRED_API_KEY"):
        FredVintageAdapter(api_key=None).fetch(
            spec,
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
        )

    transport = FakeTransport({"count": 2, "observations": [{"date": "2024-01-01"}]})
    with pytest.raises(MacroIngestError, match="truncated"):
        FredVintageAdapter(api_key="secret", transport=transport).fetch(
            spec,
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
        )


def test_eia_adapter_rejects_rows_without_release_timestamp() -> None:
    blocked = load_macro_registry().by_id()["working_natural_gas_storage"]
    spec = blocked.model_copy(
        update={
            "enabled": True,
            "source": SourceKind.EIA,
            "source_code": "natural-gas/stor/wkly/data",
            "blocked_reason": None,
            "release_lag_policy": "explicit_release_at_ts",
        }
    )
    transport = FakeTransport({"response": {"data": [{"period": "2024-01-05", "value": 100}]}})

    with pytest.raises(MacroIngestError, match="without release_at_ts"):
        EiaV2Adapter(api_key="secret", transport=transport).fetch(
            spec,
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
        )


def test_fixture_cannot_activate_blocked_series(tmp_path: Path) -> None:
    fixture = tmp_path / "fixture.json"
    fixture.write_text(
        json.dumps(
            {
                "series": {
                    "working_natural_gas_storage": {
                        "records": [{"date": "2024-01-01", "value": "1"}]
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(MacroIngestError, match="cannot activate blocked"):
        load_fixture_batches(fixture, load_macro_registry())


def test_credentials_use_process_environment_over_dotenv(tmp_path: Path) -> None:
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text("FRED_API_KEY=dotenv-secret\nEIA_API_KEY=eia-secret\n", encoding="utf-8")

    credentials = load_source_credentials(
        environment={"FRED_API_KEY": "process-secret"},
        dotenv_path=dotenv_path,
    )

    assert credentials.fred_api_key == "process-secret"
    assert credentials.eia_api_key == "eia-secret"
    assert "secret" not in repr(credentials)
