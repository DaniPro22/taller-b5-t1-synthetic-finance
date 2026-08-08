from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from synthfinance.constraints.base import ConstraintType
from synthfinance.constraints.registry import (
    ConstraintRegistryError,
    load_constraint_registry,
    load_projection_config,
)


def test_registry_maps_exactly_15_macro_and_10_fundamentals() -> None:
    macro, fundamentals = load_constraint_registry()

    assert len(macro.entries) == 15
    assert len(fundamentals.entries) == 10
    assert len({item.variable_id for item in (*macro.entries, *fundamentals.entries)}) == 25
    assert {item.constraint_type for item in macro.entries} == set(ConstraintType)
    assert "liabilities" not in {item.variable_id for item in fundamentals.entries}
    assert "free_cash_flow" not in {item.variable_id for item in fundamentals.entries}


def test_registry_preserves_price_and_reference_semantics() -> None:
    macro, _ = load_constraint_registry()
    items = {item.variable_id: item for item in macro.entries}

    assert items["average_retail_electricity_price"].constraint_type is ConstraintType.FLOW_AVERAGE
    for variable_id in (
        "core_cpi",
        "industrial_production",
        "final_demand_energy_ppi",
        "utilities_value_added_share_gdp",
    ):
        assert items[variable_id].constraint_type is ConstraintType.REFERENCE_VALUE


def test_tolerances_are_explicit_and_unit_aware() -> None:
    macro, fundamentals = load_constraint_registry()
    entries = (*macro.entries, *fundamentals.entries)

    assert all(item.abs_tol > 0 and item.rel_tol >= 0 for item in entries)
    assert all(item.source_resolution and item.justification for item in entries)
    assert len({(item.unit, item.abs_tol) for item in entries}) > 8


def test_projection_policy_freezes_original_float64_and_no_silent_clipping() -> None:
    policy = load_projection_config()

    assert policy["calculation"]["dtype"] == "float64"
    assert policy["calculation"]["units"] == "original"
    assert policy["calculation"]["silent_clipping"] == "forbidden"
    assert policy["modes"]["bridge_reconstruction"]["downstream_allowed"] is False


def test_registry_rejects_missing_frozen_variable(tmp_path: Path) -> None:
    source = Path("configs/constraints/macro.yaml")
    payload = yaml.safe_load(source.read_text(encoding="utf-8"))
    payload["entries"] = payload["entries"][:-1]
    broken = tmp_path / "macro.yaml"
    broken.write_text(yaml.safe_dump(payload), encoding="utf-8")

    with pytest.raises(ConstraintRegistryError, match="frozen 15"):
        load_constraint_registry(macro_path=broken)
