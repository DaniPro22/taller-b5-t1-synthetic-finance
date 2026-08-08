"""Registry for common reference methods, separate from four advanced slots."""

from __future__ import annotations

from synthfinance.models.base import BaseSyntheticGenerator

REFERENCE_GENERATOR_ID = "baseline_simple"


def get_reference_generator(generator_id: str) -> type[BaseSyntheticGenerator]:
    if generator_id != REFERENCE_GENERATOR_ID:
        raise KeyError(f"unregistered reference generator: {generator_id}")
    from synthfinance.models.baseline import BaselineSimpleGenerator

    return BaselineSimpleGenerator


def reference_generator_ids() -> tuple[str, ...]:
    return (REFERENCE_GENERATOR_ID,)
