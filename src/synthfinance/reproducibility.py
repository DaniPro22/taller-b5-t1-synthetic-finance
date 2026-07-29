"""Seed all available random-number generators through one shared function."""

from __future__ import annotations

import os
import random
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class SeedReport:
    """Record which optional libraries were seeded."""

    seed: int
    python: bool
    numpy: bool
    torch: bool
    deterministic: bool

    def to_dict(self) -> dict[str, bool | int]:
        return asdict(self)


def seed_everything(seed: int, *, deterministic: bool = True) -> SeedReport:
    """Seed Python, NumPy and PyTorch when those libraries are installed."""

    if seed < 0:
        raise ValueError("seed must be non-negative")

    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)

    numpy_seeded = False
    try:
        import numpy as np

        np.random.seed(seed)
        numpy_seeded = True
    except ImportError:
        pass

    torch_seeded = False
    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        if deterministic:
            torch.use_deterministic_algorithms(True, warn_only=True)
        torch_seeded = True
    except ImportError:
        pass

    return SeedReport(
        seed=seed,
        python=True,
        numpy=numpy_seeded,
        torch=torch_seeded,
        deterministic=deterministic,
    )
