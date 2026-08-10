"""Frozen Phase 6 registry tests."""

from synthfinance.data.panel_registry import load_panel_registry, panel_registry_hash


def test_panel_registry_freezes_cardinality_roles_and_prohibitions() -> None:
    registry = load_panel_registry()

    assert registry.status == "frozen"
    assert registry.expected_sessions == 4039
    assert registry.expected_tickers == 12
    assert registry.expected_rows == 48468
    assert registry.expected_invalid_targets == 720
    assert registry.asof_policy.fundamentals_version_tiebreak == (
        "available_at_ts",
        "version_number",
        "accession_number",
    )
    assert registry.roles.targets == "label"
    assert registry.roles.raw_price_levels == "trace_only"
    assert registry.roles.adjusted_price_levels == "trace_only"
    assert all(registry.prohibited.model_dump().values())
    assert len(panel_registry_hash(registry)) == 64


def test_panel_registry_separates_applicable_and_observed_masks() -> None:
    registry = load_panel_registry()

    assert registry.sector_policy.Energy_applies_to == ("Energy",)
    assert registry.sector_policy.Utilities_applies_to == ("Utilities",)
    assert registry.sector_policy.opposite_sector_applicable_mask == 0
    assert registry.sector_policy.opposite_sector_values is None
