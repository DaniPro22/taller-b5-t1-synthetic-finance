"""Deterministic split-safe Phase 7 window indices."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from synthfinance.data.splits import embargo_session_dates, load_split_config, split_for_date
from synthfinance.data.transformations import absolute_path, canonical_hash, file_sha256
from synthfinance.settings import PROJECT_ROOT


class WindowBuildError(RuntimeError):
    """Raised when a common window violates the frozen Phase 7 contract."""


@dataclass(frozen=True)
class WindowBuildResult:
    generative: pd.DataFrame
    downstream: pd.DataFrame
    quality: dict[str, Any]
    manifest: dict[str, Any]


def load_window_config(path: Path) -> dict[str, Any]:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("status") != "frozen":
        raise WindowBuildError("window configuration must be frozen")
    expected = {"generative": (252, 20), "downstream": (60, 1)}
    for key, (lookback, stride) in expected.items():
        spec = payload.get(key, {})
        if (spec.get("lookback_sessions"), spec.get("stride"), spec.get("padding")) != (
            lookback,
            stride,
            "none",
        ):
            raise WindowBuildError(f"{key} window contract differs from the accepted ADR")
    return payload


def validate_window_index_integrity(
    result: pd.DataFrame,
    *,
    split_config: Any,
    embargoed: set[Any],
    kind: str,
) -> tuple[int, int]:
    """Compute and enforce split and embargo integrity on an index artifact."""

    if result.empty:
        return 0, 0
    starts = pd.to_datetime(result["start_date"]).dt.date
    ends = pd.to_datetime(result["end_date"]).dt.date
    declared = result["split"].astype(str).tolist()
    split_crossings = sum(
        split_for_date(start, split_config) != row_split
        or split_for_date(end, split_config) != row_split
        for start, end, row_split in zip(starts, ends, declared, strict=True)
    )
    embargo_violations = sum(
        start in embargoed or end in embargoed for start, end in zip(starts, ends, strict=True)
    )
    if split_crossings or embargo_violations:
        raise WindowBuildError(
            f"{kind} computed boundary gate failed: "
            f"split_crossings={split_crossings}, embargo_violations={embargo_violations}"
        )
    return int(split_crossings), int(embargo_violations)


def build_window_index(
    panel: pd.DataFrame,
    *,
    split_config_path: Path,
    lookback: int,
    stride: int,
    require_target_valid: bool,
    input_hash: str,
    config_hash: str,
    kind: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    required = {"ticker", "split", "decision_date", "decision_timestamp", "target_is_valid"}
    if missing := sorted(required - set(panel)):
        raise WindowBuildError(f"transformed panel is missing columns: {missing}")
    ordered = panel.sort_values(["ticker", "decision_date"], kind="stable").reset_index(drop=True)
    ordered["source_row"] = range(len(ordered))
    sessions = sorted(pd.to_datetime(ordered["decision_date"]).dt.date.unique())
    split_config = load_split_config(split_config_path)
    embargoed = embargo_session_dates(sessions, split_config)
    ordered["is_embargo"] = pd.to_datetime(ordered["decision_date"]).dt.date.isin(embargoed)
    rows: list[dict[str, Any]] = []
    incomplete_groups = 0
    invalid_target_endpoints = 0
    for (ticker, split), group in ordered.loc[~ordered["is_embargo"]].groupby(
        ["ticker", "split"], sort=True, observed=True
    ):
        group = group.sort_values("decision_date", kind="stable").reset_index(drop=True)
        if len(group) < lookback:
            incomplete_groups += 1
            continue
        for start in range(0, len(group) - lookback + 1, stride):
            window = group.iloc[start : start + lookback]
            end = window.iloc[-1]
            if require_target_valid and not bool(end["target_is_valid"]):
                invalid_target_endpoints += 1
                continue
            start_row = int(window.iloc[0]["source_row"])
            end_row = int(end["source_row"])
            window_payload = {
                "kind": kind,
                "ticker": str(ticker),
                "split": str(split),
                "start_date": str(window.iloc[0]["decision_date"]),
                "end_date": str(end["decision_date"]),
                "lookback": lookback,
                "stride": stride,
                "input_hash": input_hash,
                "config_hash": config_hash,
            }
            row = {
                "window_id": canonical_hash(window_payload)[:24],
                "ticker": str(ticker),
                "split": str(split),
                "start_date": window.iloc[0]["decision_date"],
                "end_date": end["decision_date"],
                "start_row": start_row,
                "end_row": end_row,
                "lookback_sessions": lookback,
                "stride": stride,
                "input_hash": input_hash,
                "config_hash": config_hash,
            }
            if require_target_valid:
                row.update(
                    {
                        "decision_timestamp": end["decision_timestamp"],
                        "target_is_valid": True,
                        "future_realized_volatility_20d": end["future_realized_volatility_20d"],
                        "future_total_return_20d": end["future_total_return_20d"],
                    }
                )
            rows.append(row)
    result = pd.DataFrame(rows)
    split_crossings = 0
    embargo_violations = 0
    if not result.empty:
        if result["window_id"].duplicated().any():
            raise WindowBuildError(f"{kind} window ids are not unique")
        if not result["lookback_sessions"].eq(lookback).all():
            raise WindowBuildError(f"{kind} window length mismatch")
        if require_target_valid and not result["target_is_valid"].all():
            raise WindowBuildError("downstream index contains an invalid target")
        split_crossings, embargo_violations = validate_window_index_integrity(
            result, split_config=split_config, embargoed=embargoed, kind=kind
        )
    summary = {
        "kind": kind,
        "windows": len(result),
        "by_split": {
            str(key): int(value)
            for key, value in result["split"].value_counts().sort_index().items()
        }
        if not result.empty
        else {},
        "lookback_sessions": lookback,
        "stride": stride,
        "embargo_sessions_per_boundary": split_config.embargo_sessions,
        "embargo_rows_excluded": int(ordered["is_embargo"].sum()),
        "incomplete_groups": incomplete_groups,
        "invalid_target_endpoints": invalid_target_endpoints,
        "split_crossings": int(split_crossings),
        "embargo_violations": int(embargo_violations),
    }
    return result, summary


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


def build_window_artifacts(config_path: Path) -> WindowBuildResult:
    config = load_window_config(config_path)
    panel_path = absolute_path(config["input_panel"])
    transform_manifest_path = absolute_path(config["input_manifest"])
    split_config_path = absolute_path(config["split_config"])
    if not panel_path.is_file() or not transform_manifest_path.is_file():
        raise WindowBuildError("transformed panel and manifest must exist before building windows")
    transform_manifest = json.loads(transform_manifest_path.read_text(encoding="utf-8"))
    if transform_manifest.get("status") != "CERTIFIED":
        raise WindowBuildError("transformation manifest is not CERTIFIED")
    input_hash = file_sha256(panel_path)
    certified = transform_manifest.get("files", {}).get(panel_path.name, {}).get("sha256")
    if certified != input_hash:
        raise WindowBuildError("transformed panel hash differs from its manifest")
    config_hash = file_sha256(config_path)
    panel = pd.read_parquet(panel_path)
    generative, generative_quality = build_window_index(
        panel,
        split_config_path=split_config_path,
        lookback=int(config["generative"]["lookback_sessions"]),
        stride=int(config["generative"]["stride"]),
        require_target_valid=False,
        input_hash=input_hash,
        config_hash=config_hash,
        kind="generative",
    )
    downstream, downstream_quality = build_window_index(
        panel,
        split_config_path=split_config_path,
        lookback=int(config["downstream"]["lookback_sessions"]),
        stride=int(config["downstream"]["stride"]),
        require_target_valid=True,
        input_hash=input_hash,
        config_hash=config_hash,
        kind="downstream",
    )
    quality = {
        "status": "CERTIFIED",
        "generative": generative_quality,
        "downstream": downstream_quality,
        "gates": {
            "split_crossings": int(
                generative_quality["split_crossings"] + downstream_quality["split_crossings"]
            ),
            "embargo_violations": int(
                generative_quality["embargo_violations"] + downstream_quality["embargo_violations"]
            ),
            "materialized_feature_value_columns": len(
                {
                    column
                    for column in (*generative.columns, *downstream.columns)
                    if column.endswith(("__scaled", "__value"))
                }
            ),
            "padding_rows": int(
                (generative["lookback_sessions"] != config["generative"]["lookback_sessions"]).sum()
                + (
                    downstream["lookback_sessions"] != config["downstream"]["lookback_sessions"]
                ).sum()
            ),
        },
    }
    if any(value != 0 for value in quality["gates"].values()):
        raise WindowBuildError(f"computed window quality gate failed: {quality['gates']}")
    output_root = absolute_path(config["output_root"])
    paths = {
        "generative": output_root / config["generative"]["filename"],
        "downstream": output_root / config["downstream"]["filename"],
        "quality": output_root / config["quality_filename"],
        "manifest": output_root / config["manifest_filename"],
    }
    if not all(_git_ignores(path) for path in paths.values()):
        raise WindowBuildError("one or more complete window outputs are not ignored by Git")
    output_root.mkdir(parents=True, exist_ok=True)
    generative.to_parquet(paths["generative"], index=False)
    downstream.to_parquet(paths["downstream"], index=False)
    paths["quality"].write_text(json.dumps(quality, indent=2, sort_keys=True), encoding="utf-8")
    manifest = {
        "status": "CERTIFIED",
        "schema_version": "1.0.0",
        "input": {"path": config["input_panel"], "sha256": input_hash},
        "config": {"path": str(config_path.relative_to(PROJECT_ROOT)), "sha256": config_hash},
        "files": {},
        "lineage": "transformed panel -> split and embargo filter -> deterministic row indices",
    }
    for key in ("generative", "downstream", "quality"):
        path = paths[key]
        manifest["files"][path.name] = {
            "sha256": file_sha256(path),
            "bytes": path.stat().st_size,
            "rows": len(generative)
            if key == "generative"
            else len(downstream)
            if key == "downstream"
            else None,
        }
    paths["manifest"].write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return WindowBuildResult(generative, downstream, quality, manifest)
