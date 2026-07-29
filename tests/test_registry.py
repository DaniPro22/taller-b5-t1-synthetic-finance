"""Contract tests for the frozen Macro MVP feature registry."""

from __future__ import annotations

from collections import Counter

import pytest
from pydantic import ValidationError

from synthfinance.data.registry import MacroRegistry, load_macro_registry, macro_registry_hash


def test_default_registry_freezes_18_series_and_frequency_mix() -> None:
    registry = load_macro_registry()

    assert len(registry.entries) == 18
    assert len(registry.enabled_entries) == 10
    assert len(registry.blocked_entries) == 8
    assert Counter(entry.native_frequency.value for entry in registry.entries) == {
        "weekly": 7,
        "monthly": 9,
        "quarterly": 2,
    }
    assert len({entry.series_id for entry in registry.entries}) == 18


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

    with pytest.raises(ValidationError, match="exactly 18"):
        MacroRegistry.model_validate(payload)
