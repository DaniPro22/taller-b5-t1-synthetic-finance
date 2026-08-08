"""Build and certify native Tiingo prices, corporate actions and 20-session targets."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from synthfinance.data.calendars import (
    build_us_equity_decision_calendar,
    compare_us_equity_calendars,
)
from synthfinance.data.market_ingest import MarketBatch
from synthfinance.data.market_registry import (
    MarketSourceConfig,
    MarketTargetConfig,
    MarketUniverse,
    config_hash,
)
from synthfinance.data.market_targets import build_forward_targets
from synthfinance.data.splits import ChronologicalSplitConfig, split_for_date


class MarketBuildError(RuntimeError):
    """Raised when a mandatory Phase 5 quality gate fails."""


def _market_copy_integrity(
    source_frames: list[pd.DataFrame], actual: pd.DataFrame
) -> dict[str, int]:
    """Prove the native price artifact is an unchanged concatenation of provider rows."""

    expected = (
        pd.concat(source_frames, ignore_index=True)
        .sort_values(["ticker", "date"], kind="stable")
        .reset_index(drop=True)
    )
    observed = actual.sort_values(["ticker", "date"], kind="stable").reset_index(drop=True)
    keys = ["ticker", "date"]
    key_mismatches = 0
    if len(expected) != len(observed):
        key_mismatches = abs(len(expected) - len(observed))
    elif not expected[keys].equals(observed[keys]):
        key_mismatches = int((expected[keys] != observed[keys]).any(axis=1).sum())
    numeric_columns = [
        column
        for column in expected.columns
        if column in observed and pd.api.types.is_numeric_dtype(expected[column])
    ]
    changed_values = 0
    if len(expected) == len(observed):
        for column in numeric_columns:
            left = pd.to_numeric(expected[column], errors="coerce").to_numpy(dtype=np.float64)
            right = pd.to_numeric(observed[column], errors="coerce").to_numpy(dtype=np.float64)
            changed_values += int((~np.isclose(left, right, equal_nan=True, rtol=0, atol=0)).sum())
    else:
        changed_values = len(expected) + len(observed)
    return {
        "source_rows": len(expected),
        "output_rows": len(observed),
        "key_or_row_mismatches": key_mismatches,
        "changed_numeric_values": changed_values,
    }


@dataclass(frozen=True)
class MarketBuildResult:
    prices: pd.DataFrame
    corporate_actions: pd.DataFrame
    calendar: pd.DataFrame
    targets: pd.DataFrame
    quality: dict[str, Any]
    manifest: dict[str, Any]
    sample: pd.DataFrame


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_ignores(path: Path) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", str(path)],
        check=False,
        capture_output=True,
    )
    return result.returncode == 0


def _symbol_quality(
    prices: pd.DataFrame,
    calendar: pd.DataFrame,
    targets: pd.DataFrame,
    split_config: ChronologicalSplitConfig,
) -> list[dict[str, Any]]:
    expected = tuple(calendar["session_date"])
    expected_set = set(expected)
    entries: list[dict[str, Any]] = []
    numeric_fields = [
        "open",
        "high",
        "low",
        "close",
        "volume",
        "adjOpen",
        "adjHigh",
        "adjLow",
        "adjClose",
        "adjVolume",
        "divCash",
        "splitFactor",
    ]
    for ticker, group in prices.groupby("ticker", sort=True):
        dates = group["date"].dt.date
        gaps = sorted(expected_set - set(dates))
        log_returns = (
            group.sort_values("date")["adjClose"]
            .map(float)
            .map(lambda value: value if value > 0 else float("nan"))
        )
        log_returns = (log_returns / log_returns.shift(1)).map(
            lambda value: float("nan") if pd.isna(value) else __import__("math").log(value)
        )
        symbol_targets = targets.loc[targets["ticker"] == ticker]
        reasons = (
            symbol_targets.loc[~symbol_targets["target_is_valid"], "target_invalid_reason"]
            .value_counts()
            .sort_index()
            .to_dict()
        )
        target_coverage = {
            name: {
                "rows": int((symbol_targets["split"] == name).sum()),
                "valid": int(
                    ((symbol_targets["split"] == name) & symbol_targets["target_is_valid"]).sum()
                ),
                "invalid": int(
                    ((symbol_targets["split"] == name) & ~symbol_targets["target_is_valid"]).sum()
                ),
            }
            for name in ("train", "validation", "test")
        }
        coverage = {
            name: int(sum(split_for_date(value, split_config) == name for value in dates))
            for name in ("train", "validation", "test")
        }
        entries.append(
            {
                "ticker": ticker,
                "source_symbol": group["source_symbol"].iloc[0],
                "role": group["role"].iloc[0],
                "exchange": group["exchange"].iloc[0],
                "calendar": group["calendar"].iloc[0],
                "rows": len(group),
                "first_session": min(dates).isoformat(),
                "last_session": max(dates).isoformat(),
                "expected_sessions": len(expected),
                "observed_sessions": len(set(dates) & expected_set),
                "gaps": len(gaps),
                "gap_dates": [value.isoformat() for value in gaps[:20]],
                "duplicates": int(group.duplicated(["ticker", "date"]).sum()),
                "nonpositive_prices": int(
                    (
                        group[
                            [
                                "open",
                                "high",
                                "low",
                                "close",
                                "adjOpen",
                                "adjHigh",
                                "adjLow",
                                "adjClose",
                            ]
                        ]
                        <= 0
                    )
                    .sum()
                    .sum()
                ),
                "nulls": {name: int(group[name].isna().sum()) for name in numeric_fields},
                "extreme_abs_log_returns_over_50pct": int((log_returns.abs() > 0.5).sum()),
                "max_abs_log_return": float(log_returns.abs().max()),
                "dividend_events": int((group["divCash"] != 0).sum()),
                "split_events": int((group["splitFactor"] != 1).sum()),
                "coverage_by_split": coverage,
                "valid_targets": int(symbol_targets["target_is_valid"].sum()),
                "invalid_targets": int((~symbol_targets["target_is_valid"]).sum()),
                "invalid_reasons": reasons,
                "target_coverage_by_split": target_coverage,
                "response_sha256": group["lineage"].map(json.loads).iloc[0]["response_sha256"],
            }
        )
    return entries


def build_market_artifacts(
    *,
    universe: MarketUniverse,
    source_config: MarketSourceConfig,
    target_config: MarketTargetConfig,
    split_config: ChronologicalSplitConfig,
    batches: dict[str, MarketBatch],
    output_root: Path,
    sample_path: Path,
    contract_version: str,
    project_config_hash: str,
) -> MarketBuildResult:
    """Build all approved Phase 5 outputs and fail closed on coverage gaps."""

    expected = {item.canonical_ticker for item in universe.enabled_symbols}
    if set(batches) != expected:
        raise MarketBuildError(
            f"market batches differ from frozen universe: {sorted(set(batches) ^ expected)}"
        )
    comparison = compare_us_equity_calendars(universe.period_start, universe.period_end)
    if not comparison["equivalent"]:
        raise MarketBuildError("XNYS/XNAS calendars are not equivalent")
    calendar = build_us_equity_decision_calendar(
        universe.period_start,
        universe.period_end,
        decision_delay_seconds=target_config.decision_delay_seconds_after_close,
    )
    calendar["split"] = [split_for_date(value, split_config) for value in calendar["session_date"]]
    prices = pd.concat([batches[name].prices for name in sorted(batches)], ignore_index=True)
    prices = prices.sort_values(["ticker", "date"], kind="stable").reset_index(drop=True)
    copy_integrity = _market_copy_integrity(
        [batches[name].prices for name in sorted(batches)], prices
    )
    if copy_integrity["key_or_row_mismatches"] or copy_integrity["changed_numeric_values"]:
        raise MarketBuildError(f"native market rows were modified: {copy_integrity}")
    if prices["date"].dt.date.max() > universe.period_end:
        raise MarketBuildError("market dataset contains rows after the frozen cutoff")
    price_target_input = prices.loc[
        prices["role"] == "target", ["ticker", "date", "adjClose"]
    ].rename(columns={"date": "session_date", "adjClose": "total_return_price"})
    price_target_input["session_date"] = price_target_input["session_date"].dt.date
    targets = build_forward_targets(
        price_target_input,
        calendar,
        horizon_sessions=target_config.horizon_sessions,
        annualization_sessions=target_config.annualization_sessions,
    )
    actions = prices.loc[(prices["divCash"] != 0) | (prices["splitFactor"] != 1)].copy()

    symbol_quality = _symbol_quality(prices, calendar, targets, split_config)
    incomplete = [item["ticker"] for item in symbol_quality if item["gaps"] or item["duplicates"]]
    nonpositive = [item["ticker"] for item in symbol_quality if item["nonpositive_prices"]]
    required_outputs = [
        output_root / "native" / "market_prices_daily.parquet",
        output_root / "native" / "market_corporate_actions.parquet",
        output_root / "native" / "decision_calendar_nyse.parquet",
        output_root / "targets" / "market_targets_20d.parquet",
        output_root / "market_quality.json",
        output_root / "market_manifest.json",
    ]
    quality: dict[str, Any] = {
        "schema_version": "1.0",
        "status": "CERTIFIED" if not incomplete and not nonpositive else "BLOCKED",
        "period_start": universe.period_start.isoformat(),
        "period_end": universe.period_end.isoformat(),
        "calendar_comparison": comparison,
        "summary": {
            "symbols": prices["ticker"].nunique(),
            "targets_symbols": targets["ticker"].nunique(),
            "benchmark_symbols": int(prices.loc[prices["role"] == "benchmark", "ticker"].nunique()),
            "price_rows": len(prices),
            "corporate_action_rows": len(actions),
            "calendar_rows": len(calendar),
            "target_rows": len(targets),
            "valid_targets": int(targets["target_is_valid"].sum()),
            "invalid_targets": int((~targets["target_is_valid"]).sum()),
        },
        "invariants": {
            "exact_universe_12_plus_3": prices["ticker"].nunique() == 15,
            "targets_only_12": set(targets["ticker"])
            == {item.canonical_ticker for item in universe.target_symbols},
            "xnys_xnas_equivalent": comparison["equivalent"],
            "decision_strictly_after_close": bool(
                (calendar["decision_timestamp"] > calendar["market_close"]).all()
            ),
            "utc_timestamps": str(prices["date"].dtype) == "datetime64[ns, UTC]"
            and str(calendar["decision_timestamp"].dtype) == "datetime64[ns, UTC]",
            "cutoff_applied": prices["date"].dt.date.max() <= universe.period_end,
            "complete_symbol_coverage": not incomplete,
            "zero_nonpositive_prices": not nonpositive,
            "zero_target_key_duplicates": int(
                targets.duplicated(["ticker", "decision_date"]).sum()
            ),
            "forward_filled_or_fabricated_rows": copy_integrity["key_or_row_mismatches"],
            "interpolated_or_changed_values": copy_integrity["changed_numeric_values"],
            "adj_close_only_for_targets": set(price_target_input.columns)
            == {"ticker", "session_date", "total_return_price"},
            "div_cash_not_added_to_returns": "divCash" not in price_target_input.columns,
            "outputs_ignored": all(_git_ignores(path) for path in required_outputs),
        },
        "manual_audits": {
            "dividend_example": actions.loc[actions["divCash"] != 0, ["ticker", "date", "divCash"]]
            .head(1)
            .to_dict("records"),
            "split_example": actions.loc[
                actions["splitFactor"] != 1, ["ticker", "date", "splitFactor"]
            ]
            .head(1)
            .to_dict("records"),
            "ctra_2021_rows": int(
                prices.loc[
                    (prices["ticker"] == "CTRA")
                    & prices["date"].dt.date.between(
                        pd.Timestamp("2021-09-27").date(), pd.Timestamp("2021-10-08").date()
                    )
                ].shape[0]
            ),
            "aep_calendar_gaps": next(
                item["gaps"] for item in symbol_quality if item["ticker"] == "AEP"
            ),
            "early_closes": int(
                (
                    (calendar["market_close"] - calendar["market_open"]).dt.total_seconds()
                    < 6.5 * 3600
                ).sum()
            ),
            "last_20_invalid_per_target": all(
                (~group.tail(20)["target_is_valid"]).all() for _, group in targets.groupby("ticker")
            ),
            "split_boundary_invalid": int(
                (targets["target_invalid_reason"] == "crosses_split_boundary").sum()
            ),
        },
        "symbols": symbol_quality,
        "native_copy_integrity": copy_integrity,
    }
    bool_gates = [value for value in quality["invariants"].values() if isinstance(value, bool)]
    zero_gates = (
        "zero_target_key_duplicates",
        "forward_filled_or_fabricated_rows",
        "interpolated_or_changed_values",
    )
    if not all(bool_gates) or any(quality["invariants"][name] != 0 for name in zero_gates):
        quality["status"] = "BLOCKED"
    if quality["status"] != "CERTIFIED":
        raise MarketBuildError(
            f"market quality gates failed: incomplete={incomplete}, nonpositive={nonpositive}"
        )

    output_root.mkdir(parents=True, exist_ok=True)
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".market-", dir=output_root) as temp:
        temp_root = Path(temp)
        datasets = {
            "native/market_prices_daily.parquet": prices,
            "native/market_corporate_actions.parquet": actions,
            "native/decision_calendar_nyse.parquet": calendar,
            "targets/market_targets_20d.parquet": targets,
        }
        files: dict[str, Any] = {}
        for relative, frame in datasets.items():
            path = temp_root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            frame.to_parquet(path, index=False)
            files[relative] = {
                "path": relative,
                "rows": len(frame),
                "columns": len(frame.columns),
                "sha256": _file_sha256(path),
            }
        quality["files"] = files
        quality_path = temp_root / "market_quality.json"
        quality_path.write_text(
            json.dumps(quality, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8"
        )
        files["market_quality.json"] = {
            "path": "market_quality.json",
            "sha256": _file_sha256(quality_path),
        }
        identity = {
            "universe": config_hash(universe),
            "source": config_hash(source_config),
            "targets": config_hash(target_config),
            "data": {key: value["sha256"] for key, value in files.items()},
        }
        identity_hash = sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        run_id = f"market-targets-{identity_hash[:16]}"
        manifest: dict[str, Any] = {
            "schema_version": "1.0",
            "status": "CERTIFIED",
            "run_id": run_id,
            "contract_version": contract_version,
            "project_config_hash": project_config_hash,
            "registry_version": universe.registry_version,
            "configuration_hashes": {
                "market_universe": config_hash(universe),
                "market_source": config_hash(source_config),
                "market_targets": config_hash(target_config),
            },
            "period_start": universe.period_start.isoformat(),
            "period_end": universe.period_end.isoformat(),
            "source": {
                "id": source_config.source_id,
                "authentication": "authorization_header",
                "raw_persisted": False,
                "redistribution": "prohibited_without_written_permission",
            },
            "files": {**files, "market_manifest.json": {"path": "market_manifest.json"}},
        }
        manifest_path = temp_root / "market_manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        for relative in datasets:
            destination = output_root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.replace(temp_root / relative, destination)
        os.replace(quality_path, output_root / "market_quality.json")
        os.replace(manifest_path, output_root / "market_manifest.json")

    sample = pd.concat(
        [group.loc[group["target_is_valid"]].head(1) for _, group in targets.groupby("ticker")]
        + [group.tail(1) for _, group in targets.groupby("ticker")],
        ignore_index=True,
    )
    sample.to_csv(sample_path, index=False, lineterminator="\n")
    return MarketBuildResult(prices, actions, calendar, targets, quality, manifest, sample)
