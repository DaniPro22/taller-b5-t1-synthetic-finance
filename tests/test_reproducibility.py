"""Seed behavior must be deterministic even without optional ML libraries."""

from __future__ import annotations

import random

import pytest

from synthfinance.reproducibility import seed_everything


def test_seed_everything_repeats_python_sequence() -> None:
    first_report = seed_everything(42)
    first = [random.random() for _ in range(4)]

    second_report = seed_everything(42)
    second = [random.random() for _ in range(4)]

    assert first == second
    assert first_report.seed == second_report.seed == 42
    assert first_report.python is True


def test_negative_seed_is_rejected() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        seed_everything(-1)
