"""Contract tests for the frozen Macro MVP feature registry."""

from __future__ import annotations

from collections import Counter

import pytest
from pydantic import ValidationError

from synthfinance.data.registry import MacroRegistry, load_macro_registry, macro_registry_hash


def test_default_registry_freezes_15_series_with_5_5_5_groups() -> None:
    registry = load_macro_registry()

    assert len(registry.entries) == 15
    assert len(registry.enabled_entries) == 15
    assert len(registry.blocked_entries) == 0
    assert Counter(entry.sector_scope for entry in registry.entries) == {
        "global": 5,
        "Energy": 5,
        "Utilities": 5,
    }
    assert Counter(entry.native_frequency.value for entry in registry.entries) == {
        "weekly": 4,
        "monthly": 9,
        "quarterly": 2,
    }
    assert "daily" not in {entry.native_frequency.value for entry in registry.entries}
    assert len({entry.series_id for entry in registry.entries}) == 15
    assert registry.period_start.isoformat() == "2010-01-01"
    assert registry.period_end.isoformat() == "2026-01-23"
    assert registry.vintage_policy == "release_aware_latest_vintage"


def test_registry_hash_is_deterministic() -> None:
    first = load_macro_registry()
    second = load_macro_registry()

    assert macro_registry_hash(first) == macro_registry_hash(second)
    assert len(macro_registry_hash(first)) == 64


def test_enabled_entry_requires_resolved_source_code() -> None:
    payload = load_macro_registry().model_dump(mode="python")
    payload["entries"][0]["source_code"] = None

    with pytest.raises(ValidationError, match="enabled entries require source_code"):
        MacroRegistry.model_validate(payload)


def test_registry_rejects_shape_drift() -> None:
    payload = load_macro_registry().model_dump(mode="python")
    payload["entries"] = payload["entries"][:-1]

    with pytest.raises(ValidationError, match="exactly 15"):
        MacroRegistry.model_validate(payload)


def test_registry_rejects_group_distribution_drift() -> None:
    payload = load_macro_registry().model_dump(mode="python")
    payload["entries"][0]["sector_scope"] = "Energy"

    with pytest.raises(ValidationError, match="5/5/5"):
        MacroRegistry.model_validate(payload)


def test_eia_entries_freeze_endpoints_fields_and_facets() -> None:
    registry = load_macro_registry()
    eia_entries = [entry for entry in registry.entries if entry.source.value == "eia"]

    assert len(eia_entries) == 7
    assert all(entry.source_endpoint for entry in eia_entries)
    assert all(entry.source_data_field for entry in eia_entries)
    assert all(entry.source_facets for entry in eia_entries)
    assert {entry.source_endpoint for entry in eia_entries} == {
        "petroleum/stoc/wstk",
        "petroleum/sum/sndw",
        "natural-gas/stor/wkly",
        "natural-gas/prod/sum",
        "electricity/retail-sales",
        "electricity/electric-power-operational-data",
    }
