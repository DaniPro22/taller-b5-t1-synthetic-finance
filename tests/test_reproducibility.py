"""Seed behavior must be deterministic even without optional ML libraries."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from synthfinance.reproducibility import code_fingerprint, seed_everything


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


def test_code_fingerprint_changes_only_for_explicit_productive_sources(tmp_path: Path) -> None:
    productive = tmp_path / "model.py"
    irrelevant = tmp_path / "notes.md"
    productive.write_text("value = 1\n", encoding="utf-8")
    irrelevant.write_text("first\n", encoding="utf-8")
    first = code_fingerprint(tmp_path, [productive])
    irrelevant.write_text("second\n", encoding="utf-8")
    assert code_fingerprint(tmp_path, [productive]) == first
    productive.write_text("value = 2\n", encoding="utf-8")
    assert code_fingerprint(tmp_path, [productive]) != first
