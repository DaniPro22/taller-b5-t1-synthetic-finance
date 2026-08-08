"""Safe Phase-11 artifact storage with test-output guards."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from synthfinance.downstream.contracts import SplitAccessGuard


def write_json(path: Path, payload: dict[str, Any], guard: SplitAccessGuard | None = None) -> None:
    guard = guard or SplitAccessGuard()
    guard.validate_output_path(path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(serialized)


def write_parquet(path: Path, frame: pd.DataFrame, guard: SplitAccessGuard | None = None) -> None:
    guard = guard or SplitAccessGuard()
    guard.validate_output_path(path.name)
    if "split" in frame and (frame["split"].astype(str) == "test").any():
        guard.validate_materialized(
            frame["split"].unique(), ["train", "validation"], operation="artifact write"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)
