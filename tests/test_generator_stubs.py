"""Four neutral stubs import and fail without writing."""

from __future__ import annotations

from pathlib import Path

import pytest

from synthfinance.models.registry import EXPECTED_GENERATOR_IDS, load_generator_registry


@pytest.mark.parametrize("generator_id", EXPECTED_GENERATOR_IDS)
def test_stub_fit_and_sample_are_informative_and_do_not_write(
    generator_id: str,
    generator_batch,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    registry = load_generator_registry()
    stub = registry.implementation_class(generator_id)()
    output = tmp_path / generator_id
    with pytest.raises(NotImplementedError, match="Phase 9 contractual stub"):
        stub._fit_impl(generator_batch, None, None)
    with pytest.raises(NotImplementedError, match="Phase 9 contractual stub"):
        stub._sample_raw_impl(generator_batch, 2, None)
    with pytest.raises(NotImplementedError, match="Phase 9 contractual stub"):
        stub.save(output)
    assert not output.exists()


@pytest.mark.parametrize("generator_id", EXPECTED_GENERATOR_IDS)
def test_stub_capabilities_are_neutral(generator_id: str) -> None:
    registry = load_generator_registry()
    stub = registry.implementation_class(generator_id)()
    assert stub.get_capabilities()["implementation_status"] == "stub"
    assert stub.get_capabilities()["framework"] is None
