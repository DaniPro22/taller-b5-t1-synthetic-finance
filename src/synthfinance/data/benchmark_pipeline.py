"""Artifact builder for the frozen Phase 7 masked daily benchmark."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from synthfinance.data.masking import MaskBuildError, build_masked_benchmark_frames
from synthfinance.data.splits import load_split_config
from synthfinance.data.transformations import absolute_path, canonical_hash, file_sha256
from synthfinance.settings import PROJECT_ROOT


class BenchmarkBuildError(RuntimeError):
    """Raised when the benchmark cannot satisfy its frozen contract."""


@dataclass(frozen=True)
class BenchmarkBuildResult:
    truth: pd.DataFrame
    masked: pd.DataFrame
    masks: pd.DataFrame
    test_manifest: dict[str, Any]
    quality: dict[str, Any]
    manifest: dict[str, Any]


def load_benchmark_config(path: Path) -> dict[str, Any]:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("status") != "frozen":
        raise BenchmarkBuildError("benchmark configuration must be frozen")
    if len(payload.get("series", [])) != 15 or payload.get("seed") != 20260731:
        raise BenchmarkBuildError("benchmark registry or seed differs from ADR 0005")
    cardinality = payload.get("cardinality", {})
    if cardinality.get("expected_output_rows") != 59985:
        raise BenchmarkBuildError("benchmark cardinality contract must freeze 59,985 rows")
    return payload


def _git_ignores(path: Path) -> bool:
    return (
        subprocess.run(
            ["git", "check-ignore", "--quiet", str(path)],
            cwd=PROJECT_ROOT,
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def _test_manifest(
    masks: pd.DataFrame,
    truth: pd.DataFrame,
    config: dict[str, Any],
    config_hash: str,
    input_hash: str,
) -> dict[str, Any]:
    test_masks = masks.loc[masks["split"].eq("test")].copy()
    test_truth = truth.loc[truth["split"].eq("test")]
    records: list[dict[str, Any]] = []
    for (scheme, ticker), group in test_masks.groupby(["mask_scheme", "ticker"], sort=True):
        records.append(
            {
                "mask_scheme": str(scheme),
                "series_id": str(ticker),
                "first_date": str(group["date"].min()),
                "last_date": str(group["date"].max()),
                "rows": len(group),
                "visible": int(group["observed_mask"].sum()),
                "hidden": int(len(group) - group["observed_mask"].sum()),
                "mask_hash": canonical_hash(
                    group[["date", "observed_mask"]].astype(str).to_dict(orient="records")
                ),
            }
        )
    return {
        "status": "FROZEN",
        "schema_version": "1.0.0",
        "split": "test",
        "series": config["series"],
        "dates": {
            "first": str(test_truth["date"].min()),
            "last": str(test_truth["date"].max()),
        },
        "seed": config["seed"],
        "construction": "deterministic_calendar_last_session",
        "config_sha256": config_hash,
        "input_sha256": input_hash,
        "records": records,
        "manifest_hash": canonical_hash(records),
    }


def build_masked_benchmark_artifacts(config_path: Path) -> BenchmarkBuildResult:
    config = load_benchmark_config(config_path)
    market_path = absolute_path(config["market_prices"])
    market_manifest_path = absolute_path(config["market_manifest"])
    split_path = absolute_path(config["split_config"])
    if not market_path.is_file() or not market_manifest_path.is_file():
        raise BenchmarkBuildError("certified Phase 5 market inputs do not exist")
    source_manifest = json.loads(market_manifest_path.read_text(encoding="utf-8"))
    if source_manifest.get("status") != "CERTIFIED":
        raise BenchmarkBuildError("market manifest is not CERTIFIED")
    input_hash = file_sha256(market_path)
    metadata = source_manifest.get("files", {}).get("native/market_prices_daily.parquet", {})
    if metadata.get("sha256") != input_hash:
        raise BenchmarkBuildError("market prices hash differs from its certified manifest")
    prices = pd.read_parquet(market_path)
    try:
        truth, masked, masks, quality_details = build_masked_benchmark_frames(
            prices,
            load_split_config(split_path),
            series=list(config["series"]),
            schemes=list(config["schemes"]),
            neutral_value=float(config["neutral_hidden_value"]),
        )
    except MaskBuildError as exc:
        raise BenchmarkBuildError(str(exc)) from exc
    cardinality = config["cardinality"]
    source_sessions = int(prices["date"].nunique())
    source_symbols = int(prices["ticker"].nunique())
    output_sessions = int(truth["date"].nunique())
    expected = {
        "source_sessions": int(cardinality["source_sessions"]),
        "source_symbols": int(cardinality["source_symbols"]),
        "output_sessions": int(cardinality["expected_output_sessions"]),
        "output_rows": int(cardinality["expected_output_rows"]),
    }
    actual = {
        "source_sessions": source_sessions,
        "source_symbols": source_symbols,
        "output_sessions": output_sessions,
        "output_rows": len(truth),
    }
    if actual != expected:
        raise BenchmarkBuildError(
            f"benchmark cardinality differs from its frozen contract: {actual} != {expected}"
        )
    config_hash = file_sha256(config_path)
    test_manifest = _test_manifest(masks, truth, config, config_hash, input_hash)
    output_root = absolute_path(config["output_root"])
    paths = {key: output_root / filename for key, filename in config["outputs"].items()}
    if not all(_git_ignores(path) for path in paths.values()):
        raise BenchmarkBuildError("one or more complete benchmark outputs are not ignored by Git")
    output_root.mkdir(parents=True, exist_ok=True)
    test_manifest_preexisting = paths["test_manifest"].exists()
    test_manifest_unchanged = True
    if paths["test_manifest"].exists():
        existing = json.loads(paths["test_manifest"].read_text(encoding="utf-8"))
        test_manifest_unchanged = existing.get("manifest_hash") == test_manifest["manifest_hash"]
        if not test_manifest_unchanged:
            raise BenchmarkBuildError(
                "frozen test mask manifest changed; tuning regeneration is forbidden"
            )
    truth.to_parquet(paths["truth"], index=False)
    masked.to_parquet(paths["masked"], index=False)
    masks.to_parquet(paths["masks"], index=False)
    paths["test_manifest"].write_text(
        json.dumps(test_manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    split_boundary_returns = int(
        truth.sort_values(["ticker", "split", "date"], kind="stable")
        .groupby(["ticker", "split"], sort=False)
        .nth(0)["daily_log_return"]
        .notna()
        .sum()
    )
    gates = {
        "hidden_non_neutral_values": quality_details["hidden_non_neutral_values"],
        "visible_value_mismatches": quality_details["visible_value_mismatches"],
        "calendar_mask_mismatches": quality_details["calendar_mask_mismatches"],
        "split_boundary_returns": split_boundary_returns,
        "outputs_not_ignored": int(not all(_git_ignores(path) for path in paths.values())),
        "frozen_test_manifest_changed": int(
            test_manifest_preexisting and not test_manifest_unchanged
        ),
    }
    if any(value != 0 for value in gates.values()):
        raise BenchmarkBuildError(f"computed benchmark gate failed: {gates}")
    quality = {
        "status": "CERTIFIED",
        "series": len(config["series"]),
        "truth_rows": len(truth),
        "masked_rows": len(masked),
        "mask_rows": len(masks),
        "cardinality": {"expected": expected, "actual": actual, "matches": True},
        **quality_details,
        "gates": gates,
    }
    paths["quality"].write_text(json.dumps(quality, indent=2, sort_keys=True), encoding="utf-8")
    manifest = {
        "status": "CERTIFIED",
        "schema_version": "1.0.0",
        "seed": config["seed"],
        "input": {"path": config["market_prices"], "sha256": input_hash},
        "config": {"path": str(config_path.relative_to(PROJECT_ROOT)), "sha256": config_hash},
        "files": {},
        "lineage": (
            "certified adjClose -> causal split-local log return -> train-only scale "
            "-> calendar mask"
        ),
    }
    row_counts = {
        "truth": len(truth),
        "masked": len(masked),
        "masks": len(masks),
        "test_manifest": None,
        "quality": None,
    }
    for key in ("truth", "masked", "masks", "test_manifest", "quality"):
        path = paths[key]
        manifest["files"][path.name] = {
            "sha256": file_sha256(path),
            "bytes": path.stat().st_size,
            "rows": row_counts[key],
        }
    paths["manifest"].write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return BenchmarkBuildResult(truth, masked, masks, test_manifest, quality, manifest)
