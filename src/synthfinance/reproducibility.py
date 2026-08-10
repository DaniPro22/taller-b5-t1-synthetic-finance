"""Seed all available random-number generators through one shared function."""

from __future__ import annotations

import os
import random
import subprocess
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path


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


def code_fingerprint(root: Path, paths: Sequence[Path]) -> str:
    """Hash an explicit, portable set of productive source files."""

    resolved_root = root.resolve()
    digest = sha256()
    for path in sorted({item.resolve() for item in paths}, key=lambda item: item.as_posix()):
        try:
            relative = path.relative_to(resolved_root).as_posix()
        except ValueError as exc:
            raise ValueError(f"fingerprint path is outside repository: {path}") from exc
        if not path.is_file():
            raise FileNotFoundError(f"fingerprint source does not exist: {relative}")
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def git_identity(root: Path) -> tuple[str, bool]:
    """Return the current commit and whether tracked files differ from it."""

    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain=v1", "--untracked-files=no"],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )
    return commit, dirty
