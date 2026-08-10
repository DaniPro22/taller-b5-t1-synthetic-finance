"""Frozen four-slot generator registry tests."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from synthfinance.models.registry import (
    EXPECTED_GENERATOR_IDS,
    GeneratorRegistryError,
    load_generator_registry,
)


def test_registry_contains_exactly_four_neutral_slots() -> None:
    registry = load_generator_registry()
    assert registry.contract_version == "2.0.1"
    assert tuple(entry.generator_id for entry in registry.generators) == EXPECTED_GENERATOR_IDS
    assert all(entry.contract_version == "2.0.1" for entry in registry.generators)
    assert all(entry.implementation_status == "stub" for entry in registry.generators)
    assert all(entry.framework is None for entry in registry.generators)


def test_registry_rejects_unknown_id() -> None:
    with pytest.raises(GeneratorRegistryError, match="unregistered"):
        load_generator_registry().get("timegan")


def test_registry_rejects_duplicates(tmp_path: Path) -> None:
    source = Path("configs/models/common_contract.yaml")
    payload = yaml.safe_load(source.read_text(encoding="utf-8"))
    payload["generators"][1]["generator_id"] = "generator_a"
    path = tmp_path / "duplicate.yaml"
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    with pytest.raises(GeneratorRegistryError, match="duplicate"):
        load_generator_registry(path)


def test_registry_imports_without_heavy_frameworks() -> None:
    registry = load_generator_registry()
    for generator_id in EXPECTED_GENERATOR_IDS:
        implementation = registry.implementation_class(generator_id)
        assert implementation.generator_id == generator_id
        assert implementation.get_contract_version() == "2.0.1"
