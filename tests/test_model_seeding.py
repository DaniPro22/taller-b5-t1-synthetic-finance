"""Cross-platform deterministic sample seed policy."""

from __future__ import annotations

import numpy as np

from synthfinance.data.schemas import SplitName
from synthfinance.models.seeding import BASE_SEED, derive_sample_seed, seed_matrix


def test_seed_is_stable_and_has_frozen_reference_value() -> None:
    parameters = {
        "base_seed": BASE_SEED,
        "generator_id": "generator_a",
        "run_id": "run-001",
        "split": SplitName.TRAIN,
        "window_id": "window-001",
        "sample_index": 0,
    }
    first = derive_sample_seed(**parameters)
    assert first == derive_sample_seed(**parameters)
    assert first == 11606664252919911254


def test_sample_index_and_window_id_change_seed() -> None:
    common = {
        "base_seed": BASE_SEED,
        "generator_id": "generator_a",
        "run_id": "run-001",
        "split": SplitName.TRAIN,
    }
    first = derive_sample_seed(**common, window_id="w0", sample_index=0)
    assert first != derive_sample_seed(**common, window_id="w0", sample_index=1)
    assert first != derive_sample_seed(**common, window_id="w1", sample_index=0)


def test_seed_matrix_reproducibly_drives_numpy() -> None:
    kwargs = {
        "base_seed": BASE_SEED,
        "generator_id": "generator_b",
        "run_id": "smoke",
        "split": SplitName.VALIDATION,
        "window_ids": ("w0", "w1"),
        "num_samples": 2,
    }
    seeds = seed_matrix(**kwargs)
    assert seeds.dtype == np.dtype("uint64")
    first = np.random.default_rng(int(seeds[0, 0])).normal(size=4)
    second = np.random.default_rng(int(seed_matrix(**kwargs)[0, 0])).normal(size=4)
    assert np.array_equal(first, second)
