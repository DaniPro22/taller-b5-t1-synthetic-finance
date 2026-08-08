"""Stable cross-platform sample seed derivation."""

from __future__ import annotations

import hashlib
import json

import numpy as np

from synthfinance.data.schemas import SplitName

SEED_POLICY_VERSION = "1.0.0"
SEED_ALGORITHM = "sha256_uint64_big_endian_v1"
BASE_SEED = 20260731


def derive_sample_seed(
    *,
    base_seed: int,
    generator_id: str,
    run_id: str,
    split: SplitName | str,
    window_id: str,
    sample_index: int,
) -> int:
    if base_seed < 0 or sample_index < 0:
        raise ValueError("base_seed and sample_index must be non-negative")
    split_value = split.value if isinstance(split, SplitName) else split
    payload = {
        "algorithm": SEED_ALGORITHM,
        "base_seed": base_seed,
        "generator_id": generator_id,
        "policy_version": SEED_POLICY_VERSION,
        "run_id": run_id,
        "sample_index": sample_index,
        "split": split_value,
        "window_id": window_id,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).digest()
    return int.from_bytes(digest[:8], byteorder="big", signed=False)


def seed_matrix(
    *,
    base_seed: int,
    generator_id: str,
    run_id: str,
    split: SplitName,
    window_ids: tuple[str, ...],
    num_samples: int,
) -> np.ndarray:
    if num_samples < 1:
        raise ValueError("num_samples must be at least one")
    result = np.empty((num_samples, len(window_ids)), dtype=np.uint64)
    for sample_index in range(num_samples):
        for batch_index, window_id in enumerate(window_ids):
            result[sample_index, batch_index] = derive_sample_seed(
                base_seed=base_seed,
                generator_id=generator_id,
                run_id=run_id,
                split=split,
                window_id=window_id,
                sample_index=sample_index,
            )
    result.setflags(write=False)
    return result
