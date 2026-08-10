"""Build the wide Phase 6 point-in-time state panel without transformations."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from synthfinance.data.panel_registry import PanelRegistry, panel_registry_hash
from synthfinance.settings import PROJECT_ROOT

MACRO_FILES = {
    "global": "macro_global_native.parquet",
    "Energy": "macro_energy_native.parquet",
    "Utilities": "macro_utilities_native.parquet",
}
FUNDAMENTALS_FILES = (
    "fundamentals_energy_native.parquet",
    "fundamentals_utilities_native.parquet",
)
MARKET_FILES = (
    "native/market_prices_daily.parquet",
    "native/decision_calendar_nyse.parquet",
    "targets/market_targets_20d.parquet",
)
PRICE_COLUMNS = (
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
)


class PanelBuildError(RuntimeError):
    """Raised when an input or a mandatory Phase 6 certification gate fails."""


@dataclass(frozen=True)
class PanelBuildResult:
    """In-memory panel and persisted Phase 6 audit artifacts."""

    panel: pd.DataFrame
    quality: dict[str, Any]
    manifest: dict[str, Any]
    column_dictionary: dict[str, Any]
    sample: pd.DataFrame


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_hash(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(encoded).hexdigest()


def _absolute(path: Path) -> Path:
    return path if path.is_absolute() else PROJECT_ROOT / path


def _read_manifest(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PanelBuildError(f"cannot read certified manifest {path.name}: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("status") != "CERTIFIED":
        raise PanelBuildError(f"input manifest is not CERTIFIED: {path.name}")
    return payload


def _verify_manifest_file(root: Path, manifest: dict[str, Any], relative: str) -> str:
    metadata = manifest.get("files", {}).get(relative)
    if not isinstance(metadata, dict) or not metadata.get("sha256"):
        raise PanelBuildError(f"manifest does not certify {relative}")
    path = root / relative
    if not path.is_file():
        raise PanelBuildError(f"certified input does not exist: {relative}")
    actual = _file_sha256(path)
    if actual != metadata["sha256"]:
        raise PanelBuildError(f"certified input hash mismatch: {relative}")
    return actual


def _git_ignores(path: Path) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", str(path)],
        check=False,
        capture_output=True,
        cwd=PROJECT_ROOT,
    )
    return result.returncode == 0


def _require_utc(frame: pd.DataFrame, column: str) -> None:
    if column not in frame or str(frame[column].dtype) != "datetime64[ns, UTC]":
        raise PanelBuildError(f"{column} must be datetime64[ns, UTC]")


def _base_decisions(calendar: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    required_calendar = {"session_date", "decision_timestamp", "market_open", "market_close"}
    required_targets = {
        "ticker",
        "decision_date",
        "decision_timestamp",
        "split",
        "horizon_sessions",
        "target_start_date",
        "target_end_date",
        "future_realized_volatility_20d",
        "future_total_return_20d",
        "target_is_valid",
        "target_invalid_reason",
        "max_target_market_timestamp",
    }
    if missing := sorted(required_calendar - set(calendar)):
        raise PanelBuildError(f"decision calendar is missing columns: {missing}")
    if missing := sorted(required_targets - set(targets)):
        raise PanelBuildError(f"targets are missing columns: {missing}")
    _require_utc(calendar, "decision_timestamp")
    _require_utc(targets, "decision_timestamp")
    if calendar["session_date"].duplicated().any():
        raise PanelBuildError("decision calendar has duplicate sessions")
    if targets[["ticker", "decision_date"]].duplicated().any():
        raise PanelBuildError("targets have duplicate ticker/decision keys")

    calendar_slice = calendar[
        ["session_date", "market_open", "market_close", "decision_timestamp", "calendar"]
    ].rename(columns={"session_date": "decision_date", "calendar": "decision_calendar"})
    target_copy = targets.copy()
    merged = target_copy.merge(
        calendar_slice,
        on="decision_date",
        how="left",
        validate="many_to_one",
        suffixes=("", "_calendar"),
    )
    if merged["decision_timestamp_calendar"].isna().any():
        raise PanelBuildError("a target decision is absent from the certified calendar")
    if not (merged["decision_timestamp"] == merged["decision_timestamp_calendar"]).all():
        raise PanelBuildError("target and calendar decision timestamps disagree")
    return merged.drop(columns="decision_timestamp_calendar")


def _market_state(base: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    required = {"ticker", "cik", "sector", "role", "date", *PRICE_COLUMNS}
    if missing := sorted(required - set(prices)):
        raise PanelBuildError(f"market prices are missing columns: {missing}")
    _require_utc(prices, "date")
    market = prices.copy()
    market["decision_date"] = market["date"].dt.date
    if market[["ticker", "decision_date"]].duplicated().any():
        raise PanelBuildError("market prices have duplicate ticker/session keys")

    target_market = market.loc[market["role"] == "target"].copy()
    target_columns = ["ticker", "decision_date", "cik", "sector", *PRICE_COLUMNS]
    rename = {column: f"price__{column}" for column in PRICE_COLUMNS}
    panel = base.merge(
        target_market[target_columns].rename(columns=rename),
        on=["ticker", "decision_date"],
        how="left",
        validate="one_to_one",
    )
    if panel["cik"].isna().any() or panel["sector"].isna().any():
        raise PanelBuildError("target company identity is missing from market registry")
    panel["cik"] = panel["cik"].astype("string")

    benchmarks = market.loc[market["role"] == "benchmark"]
    for ticker in sorted(benchmarks["ticker"].unique()):
        group = benchmarks.loc[benchmarks["ticker"] == ticker, ["decision_date", *PRICE_COLUMNS]]
        prefix = f"benchmark_{ticker.lower()}__"
        panel = panel.merge(
            group.rename(columns={column: f"{prefix}{column}" for column in PRICE_COLUMNS}),
            on="decision_date",
            how="left",
            validate="many_to_one",
        )
    return panel


def _macro_state_for_decisions(
    decisions: pd.DataFrame,
    observations: pd.DataFrame,
) -> pd.DataFrame:
    """Return one latest-available state per decision for one macro series."""

    required = {
        "available_at_ts",
        "value",
        "reference_end",
        "native_frequency",
        "availability_precision",
        "source",
    }
    if missing := sorted(required - set(observations)):
        raise PanelBuildError(f"macro observations are missing columns: {missing}")
    _require_utc(decisions, "decision_timestamp")
    _require_utc(observations, "available_at_ts")
    source = observations.sort_values(
        ["available_at_ts", "reference_end", "raw_hash"], kind="stable"
    ).copy()
    if source["available_at_ts"].duplicated().any():
        raise PanelBuildError("macro series has ambiguous duplicate availability timestamps")
    selected = source[
        [
            "available_at_ts",
            "value",
            "reference_end",
            "native_frequency",
            "availability_precision",
            "source",
        ]
    ]
    state = pd.merge_asof(
        decisions.sort_values("decision_timestamp"),
        selected,
        left_on="decision_timestamp",
        right_on="available_at_ts",
        direction="backward",
        allow_exact_matches=True,
    )
    state["event_flag"] = (
        state["available_at_ts"].notna()
        & state["available_at_ts"].ne(state["available_at_ts"].shift())
    ).astype("int8")
    state["observed_mask"] = state["value"].notna().astype("int8")
    delta = state["decision_timestamp"] - state["available_at_ts"]
    state["staleness_calendar_days"] = delta.dt.days.astype("Int64")
    return state.sort_index()


def _fundamental_state_timeline(observations: pd.DataFrame) -> pd.DataFrame:
    """Build event-time states using latest period, then latest version within it."""

    required = {
        "available_at_ts",
        "period_end",
        "version_number",
        "accession_number",
        "value",
        "form",
        "is_amendment",
        "is_restatement",
        "is_initial_publication",
        "is_reliable",
        "availability_precision",
        "source",
        "unit",
        "feature_type",
    }
    if missing := sorted(required - set(observations)):
        raise PanelBuildError(f"fundamental observations are missing columns: {missing}")
    _require_utc(observations, "available_at_ts")
    source = observations.copy()
    source["period_end"] = pd.to_datetime(source["period_end"], errors="raise")
    source["accession_number"] = source["accession_number"].astype(str)
    source = source.sort_values(
        ["available_at_ts", "version_number", "accession_number"], kind="stable"
    )
    best_by_period: dict[pd.Timestamp, pd.Series] = {}
    records: list[dict[str, Any]] = []
    for event_at, arrivals in source.groupby("available_at_ts", sort=True):
        for _, row in arrivals.iterrows():
            period = row["period_end"]
            current = best_by_period.get(period)
            row_key = (row["available_at_ts"], int(row["version_number"]), row["accession_number"])
            current_key = (
                (
                    current["available_at_ts"],
                    int(current["version_number"]),
                    current["accession_number"],
                )
                if current is not None
                else None
            )
            if current_key is None or row_key > current_key:
                best_by_period[period] = row
        latest_period = max(best_by_period)
        selected = best_by_period[latest_period]
        record = selected.to_dict()
        record["state_event_at_ts"] = event_at
        records.append(record)
    timeline = pd.DataFrame.from_records(records)
    timeline["state_event_at_ts"] = pd.to_datetime(timeline["state_event_at_ts"], utc=True)
    timeline["available_at_ts"] = pd.to_datetime(timeline["available_at_ts"], utc=True)
    return timeline


def _fundamental_state_for_decisions(
    decisions: pd.DataFrame,
    observations: pd.DataFrame,
) -> pd.DataFrame:
    timeline = _fundamental_state_timeline(observations)
    selected_columns = [
        "state_event_at_ts",
        "available_at_ts",
        "period_end",
        "value",
        "unit",
        "feature_type",
        "accession_number",
        "form",
        "version_number",
        "is_initial_publication",
        "is_amendment",
        "is_restatement",
        "is_reliable",
        "availability_precision",
        "source",
    ]
    state = pd.merge_asof(
        decisions.sort_values("decision_timestamp"),
        timeline[selected_columns].sort_values("state_event_at_ts"),
        left_on="decision_timestamp",
        right_on="state_event_at_ts",
        direction="backward",
        allow_exact_matches=True,
    )
    state["event_flag"] = (
        state["state_event_at_ts"].notna()
        & state["state_event_at_ts"].ne(state["state_event_at_ts"].shift())
    ).astype("int8")
    state["observed_mask"] = state["value"].notna().astype("int8")
    state["staleness_calendar_days"] = (
        state["decision_timestamp"] - state["available_at_ts"]
    ).dt.days.astype("Int64")
    return state.sort_index()


def _attach_macro(
    panel: pd.DataFrame,
    calendar: pd.DataFrame,
    macro_groups: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, dict[str, str]]:
    scopes: dict[str, str] = {}
    decisions = calendar[["session_date", "decision_timestamp"]].rename(
        columns={"session_date": "decision_date"}
    )
    for scope, observations in macro_groups.items():
        for series_id, group in observations.groupby("series_id", sort=True):
            scopes[str(series_id)] = scope
            state = _macro_state_for_decisions(decisions, group)
            prefix = f"macro_{series_id}__"
            state = state.rename(
                columns={
                    "value": f"{prefix}value",
                    "available_at_ts": f"{prefix}available_at_ts",
                    "reference_end": f"{prefix}reference_end",
                    "native_frequency": f"{prefix}native_frequency",
                    "availability_precision": f"{prefix}availability_precision",
                    "source": f"{prefix}source",
                    "event_flag": f"{prefix}release_flag",
                    "observed_mask": f"{prefix}observed_mask",
                    "staleness_calendar_days": f"{prefix}staleness_calendar_days",
                }
            ).drop(columns="decision_timestamp")
            panel = panel.merge(state, on="decision_date", how="left", validate="many_to_one")
            applicable = panel["sector"].isin(
                ("Energy", "Utilities") if scope == "global" else (scope,)
            )
            panel[f"{prefix}applicable_mask"] = applicable.astype("int8")
            panel.loc[
                ~applicable,
                [
                    f"{prefix}value",
                    f"{prefix}available_at_ts",
                    f"{prefix}reference_end",
                    f"{prefix}native_frequency",
                    f"{prefix}availability_precision",
                    f"{prefix}source",
                    f"{prefix}staleness_calendar_days",
                ],
            ] = pd.NA
            panel.loc[~applicable, f"{prefix}observed_mask"] = 0
            panel.loc[~applicable, f"{prefix}release_flag"] = 0
            panel[f"{prefix}observed_mask"] = panel[f"{prefix}observed_mask"].astype("int8")
            panel[f"{prefix}release_flag"] = panel[f"{prefix}release_flag"].astype("int8")
    return panel, scopes


def _attach_fundamentals(
    panel: pd.DataFrame,
    calendar: pd.DataFrame,
    fundamentals: pd.DataFrame,
) -> pd.DataFrame:
    decisions = calendar[["session_date", "decision_timestamp"]].rename(
        columns={"session_date": "decision_date"}
    )
    identities = panel[["ticker", "cik"]].drop_duplicates()
    features = sorted(fundamentals["feature_id"].unique())
    for feature_id in features:
        chunks: list[pd.DataFrame] = []
        for identity in identities.itertuples(index=False):
            group = fundamentals.loc[
                (fundamentals["ticker"] == identity.ticker)
                & (fundamentals["cik"].astype(str) == str(identity.cik))
                & (fundamentals["feature_id"] == feature_id)
            ]
            if group.empty:
                state = decisions.copy()
                for column in (
                    "available_at_ts",
                    "period_end",
                    "value",
                    "unit",
                    "feature_type",
                    "accession_number",
                    "form",
                    "version_number",
                    "is_initial_publication",
                    "is_amendment",
                    "is_restatement",
                    "is_reliable",
                    "availability_precision",
                    "source",
                    "state_event_at_ts",
                    "staleness_calendar_days",
                ):
                    state[column] = pd.NA
                state["event_flag"] = 0
                state["observed_mask"] = 0
            else:
                state = _fundamental_state_for_decisions(decisions, group)
            state["ticker"] = identity.ticker
            state["cik"] = identity.cik
            chunks.append(state)
        feature_state = pd.concat(chunks, ignore_index=True)
        prefix = f"fundamental_{feature_id}__"
        rename = {
            "value": f"{prefix}value",
            "available_at_ts": f"{prefix}available_at_ts",
            "period_end": f"{prefix}period_end",
            "unit": f"{prefix}unit",
            "feature_type": f"{prefix}feature_type",
            "accession_number": f"{prefix}accession_number",
            "form": f"{prefix}form",
            "version_number": f"{prefix}version_number",
            "is_initial_publication": f"{prefix}is_initial_publication",
            "is_amendment": f"{prefix}is_amendment",
            "is_restatement": f"{prefix}is_restatement",
            "is_reliable": f"{prefix}is_reliable",
            "availability_precision": f"{prefix}availability_precision",
            "source": f"{prefix}source",
            "event_flag": f"{prefix}filing_flag",
            "observed_mask": f"{prefix}observed_mask",
            "staleness_calendar_days": f"{prefix}staleness_calendar_days",
        }
        keep = ["ticker", "cik", "decision_date", *rename]
        feature_state = feature_state[keep].rename(columns=rename)
        panel = panel.merge(
            feature_state,
            on=["ticker", "cik", "decision_date"],
            how="left",
            validate="one_to_one",
        )
        panel[f"{prefix}applicable_mask"] = 1
        panel[f"{prefix}observed_mask"] = panel[f"{prefix}observed_mask"].fillna(0).astype("int8")
        panel[f"{prefix}filing_flag"] = panel[f"{prefix}filing_flag"].fillna(0).astype("int8")
    panel["cik"] = panel["cik"].astype("string")
    return panel


def _column_dictionary(panel: pd.DataFrame, macro_scopes: dict[str, str]) -> dict[str, Any]:
    labels = {
        "future_realized_volatility_20d",
        "future_total_return_20d",
        "target_is_valid",
        "target_invalid_reason",
        "target_start_date",
        "target_end_date",
        "horizon_sessions",
        "max_target_market_timestamp",
    }
    identifiers = {"ticker", "cik", "sector", "decision_date", "decision_timestamp", "split"}
    entries: list[dict[str, Any]] = []
    for column in panel.columns:
        if column in labels:
            role, trainable, source = "label", False, "market_targets_20d"
        elif column in identifiers:
            role, trainable, source = "identifier", False, "decision_grid"
        elif column.startswith("price__") or column.startswith("benchmark_"):
            role, trainable, source = "trace_only", False, "market_prices_daily"
        elif column.startswith("macro_"):
            lineage_suffixes = ("available_at_ts", "reference_end", "source")
            role = "feature" if not column.endswith(lineage_suffixes) else "lineage"
            trainable = role == "feature"
            source = "macro_native"
        elif column.startswith("fundamental_"):
            lineage_suffixes = (
                "available_at_ts",
                "period_end",
                "accession_number",
                "source",
                "form",
            )
            role = "lineage" if column.endswith(lineage_suffixes) else "feature"
            trainable = role == "feature"
            source = "fundamentals_native"
        else:
            role, trainable, source = "lineage", False, "decision_calendar"
        entries.append(
            {
                "column": column,
                "dtype": str(panel[column].dtype),
                "role": role,
                "trainable": trainable,
                "source": source,
            }
        )
    return {
        "schema_version": "1.0",
        "layout": "wide",
        "primary_key": ["decision_date", "ticker"],
        "macro_sector_scopes": macro_scopes,
        "staleness_unit": "calendar_days",
        "columns": entries,
    }


def panel_process_integrity(panel: pd.DataFrame) -> dict[str, int]:
    """Compute absence of imputation, interpolation and future-phase columns."""

    imputed_values = 0
    interpolated_changes = 0
    for prefix, event_suffix in (
        ("macro_", "__release_flag"),
        ("fundamental_", "__filing_flag"),
    ):
        value_columns = [
            column for column in panel if column.startswith(prefix) and column.endswith("__value")
        ]
        for value_column in value_columns:
            base = value_column.removesuffix("__value")
            observed_column = f"{base}__observed_mask"
            event_column = f"{base}{event_suffix}"
            imputed_values += int(
                (panel[value_column].notna() & panel[observed_column].eq(0)).sum()
            )
            changed = panel.groupby("ticker", sort=False)[value_column].transform(
                lambda values: values.ne(values.shift()) & values.notna() & values.shift().notna()
            )
            interpolated_changes += int((changed & panel[event_column].ne(1)).sum())
    return {
        "imputed_or_fabricated_values": imputed_values,
        "changes_without_release_or_filing_event": interpolated_changes,
        "transformed_source_columns": sum(
            column.startswith(("macro_", "fundamental_")) and column.endswith("__scaled")
            for column in panel
        ),
        "window_columns": sum(
            column in {"window_id", "start_row", "end_row", "lookback_sessions", "stride"}
            for column in panel
        ),
        "synthetic_columns": sum(
            "synthetic" in column or "generated" in column or column == "sample_id"
            for column in panel
        ),
    }


def build_original_panel_frame(
    *,
    registry: PanelRegistry,
    macro_groups: dict[str, pd.DataFrame],
    fundamentals: pd.DataFrame,
    market_prices: pd.DataFrame,
    calendar: pd.DataFrame,
    targets: pd.DataFrame,
    enforce_cardinality: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any], dict[str, Any]]:
    """Build and validate the wide panel entirely in memory."""

    base = _base_decisions(calendar, targets)
    panel = _market_state(base, market_prices)
    panel, macro_scopes = _attach_macro(panel, calendar, macro_groups)
    panel = _attach_fundamentals(panel, calendar, fundamentals)
    panel = panel.sort_values(["decision_date", "ticker"], kind="stable").reset_index(drop=True)

    macro_available = [c for c in panel if c.startswith("macro_") and c.endswith("available_at_ts")]
    fundamental_available = [
        c for c in panel if c.startswith("fundamental_") and c.endswith("available_at_ts")
    ]
    pit_violations = sum(
        int((panel[column].notna() & (panel[column] > panel["decision_timestamp"])).sum())
        for column in [*macro_available, *fundamental_available]
    )
    negative_staleness = sum(
        int((pd.to_numeric(panel[column], errors="coerce") < 0).sum())
        for column in panel
        if column.endswith("staleness_calendar_days")
    )
    contamination = 0
    for series_id, scope in macro_scopes.items():
        if scope == "global":
            continue
        prefix = f"macro_{series_id}__"
        opposite = panel["sector"] != scope
        contamination += int(panel.loc[opposite, f"{prefix}value"].notna().sum())
        contamination += int(panel.loc[opposite, f"{prefix}observed_mask"].sum())
        contamination += int(panel.loc[opposite, f"{prefix}applicable_mask"].sum())

    process_integrity = panel_process_integrity(panel)

    dictionary = _column_dictionary(panel, macro_scopes)
    gates: dict[str, Any] = {
        "wide_layout": not {"feature_id", "value"}.issubset(panel.columns),
        "exact_rows": len(panel) == registry.expected_rows,
        "exact_tickers": panel["ticker"].nunique() == registry.expected_tickers,
        "exact_sessions": panel["decision_date"].nunique() == registry.expected_sessions,
        "rows_per_ticker": bool(
            panel.groupby("ticker")["decision_date"].size().eq(registry.expected_sessions).all()
        ),
        "unique_decision_ticker_key": int(panel.duplicated(["decision_date", "ticker"]).sum()),
        "invalid_targets_preserved": int((~panel["target_is_valid"]).sum())
        == registry.expected_invalid_targets,
        "pit_violations": pit_violations,
        "sector_contamination": contamination,
        "negative_staleness": negative_staleness,
        "targets_are_labels_only": all(
            item["role"] == "label" and not item["trainable"]
            for item in dictionary["columns"]
            if item["column"]
            in {
                "future_realized_volatility_20d",
                "future_total_return_20d",
                "target_is_valid",
                "target_invalid_reason",
                "target_start_date",
                "target_end_date",
                "horizon_sessions",
                "max_target_market_timestamp",
            }
        ),
        "price_levels_are_trace_only": all(
            item["role"] == "trace_only" and not item["trainable"]
            for item in dictionary["columns"]
            if item["column"].startswith(("price__", "benchmark_"))
        ),
        **process_integrity,
    }
    if enforce_cardinality:
        boolean_gates = [value for value in gates.values() if isinstance(value, bool)]
        zero_gates = (
            "unique_decision_ticker_key",
            "pit_violations",
            "sector_contamination",
            "negative_staleness",
            "imputed_or_fabricated_values",
            "changes_without_release_or_filing_event",
            "transformed_source_columns",
            "window_columns",
            "synthetic_columns",
        )
        if not all(boolean_gates) or any(gates[name] != 0 for name in zero_gates):
            raise PanelBuildError(f"mandatory panel quality gate failed: {gates}")
    return panel, dictionary, gates


def build_original_panel_artifacts(
    *,
    registry: PanelRegistry,
    contract_version: str,
    project_config_hash: str,
) -> PanelBuildResult:
    """Read certified local products, build the panel and persist ignored outputs."""

    macro_root = _absolute(registry.inputs.macro_root)
    fundamentals_root = _absolute(registry.inputs.fundamentals_root)
    market_root = _absolute(registry.inputs.market_root)
    macro_manifest = _read_manifest(macro_root / registry.inputs.macro_manifest)
    fundamentals_manifest = _read_manifest(
        fundamentals_root / registry.inputs.fundamentals_manifest
    )
    market_manifest = _read_manifest(market_root / registry.inputs.market_manifest)

    input_hashes: dict[str, str] = {}
    macro_groups: dict[str, pd.DataFrame] = {}
    for scope, filename in MACRO_FILES.items():
        input_hashes[f"macro/{filename}"] = _verify_manifest_file(
            macro_root, macro_manifest, filename
        )
        macro_groups[scope] = pd.read_parquet(macro_root / filename)
    fundamental_frames = []
    for filename in FUNDAMENTALS_FILES:
        input_hashes[f"fundamentals/{filename}"] = _verify_manifest_file(
            fundamentals_root, fundamentals_manifest, filename
        )
        fundamental_frames.append(pd.read_parquet(fundamentals_root / filename))
    for filename in MARKET_FILES:
        input_hashes[f"market/{filename}"] = _verify_manifest_file(
            market_root, market_manifest, filename
        )

    panel, dictionary, gates = build_original_panel_frame(
        registry=registry,
        macro_groups=macro_groups,
        fundamentals=pd.concat(fundamental_frames, ignore_index=True),
        market_prices=pd.read_parquet(market_root / MARKET_FILES[0]),
        calendar=pd.read_parquet(market_root / MARKET_FILES[1]),
        targets=pd.read_parquet(market_root / MARKET_FILES[2]),
    )
    source_after = {
        key: _file_sha256(
            macro_root / key.removeprefix("macro/")
            if key.startswith("macro/")
            else fundamentals_root / key.removeprefix("fundamentals/")
            if key.startswith("fundamentals/")
            else market_root / key.removeprefix("market/")
        )
        for key in input_hashes
    }
    gates["sources_unchanged"] = source_after == input_hashes

    output_root = _absolute(registry.output.root)
    output_paths = {
        "panel": output_root / registry.output.panel,
        "quality": output_root / registry.output.quality,
        "manifest": output_root / registry.output.manifest,
        "column_dictionary": output_root / registry.output.column_dictionary,
    }
    gates["outputs_ignored"] = all(_git_ignores(path) for path in output_paths.values())
    if not gates["sources_unchanged"] or not gates["outputs_ignored"]:
        raise PanelBuildError("source immutability or ignored-output gate failed")

    macro_coverage = {
        series_id: {
            "applicable": int(panel[f"macro_{series_id}__applicable_mask"].sum()),
            "observed": int(panel[f"macro_{series_id}__observed_mask"].sum()),
            "releases": int(panel[f"macro_{series_id}__release_flag"].sum()),
        }
        for series_id in sorted(dictionary["macro_sector_scopes"])
    }
    fundamental_features = sorted(
        column.removeprefix("fundamental_").removesuffix("__value")
        for column in panel
        if column.startswith("fundamental_") and column.endswith("__value")
    )
    fundamental_coverage = {
        feature: {
            "observed": int(panel[f"fundamental_{feature}__observed_mask"].sum()),
            "filing_events": int(panel[f"fundamental_{feature}__filing_flag"].sum()),
        }
        for feature in fundamental_features
    }
    ticker_coverage = {
        ticker: {
            "sector": str(group["sector"].iloc[0]),
            "rows": len(group),
            "first_decision": group["decision_date"].min().isoformat(),
            "last_decision": group["decision_date"].max().isoformat(),
            "valid_targets": int(group["target_is_valid"].sum()),
            "invalid_targets": int((~group["target_is_valid"]).sum()),
            "fundamental_observed": {
                feature: int(group[f"fundamental_{feature}__observed_mask"].sum())
                for feature in fundamental_features
            },
        }
        for ticker, group in panel.groupby("ticker", sort=True)
    }
    split_coverage = {
        split: {
            "rows": len(group),
            "valid_targets": int(group["target_is_valid"].sum()),
            "invalid_targets": int((~group["target_is_valid"]).sum()),
        }
        for split, group in panel.groupby("split", sort=True)
    }
    staleness_warnings: list[dict[str, Any]] = []
    for ticker, group in panel.groupby("ticker", sort=True):
        for feature in fundamental_features:
            maximum = pd.to_numeric(
                group[f"fundamental_{feature}__staleness_calendar_days"], errors="coerce"
            ).max()
            if pd.notna(maximum) and int(maximum) > 730:
                staleness_warnings.append(
                    {
                        "ticker": ticker,
                        "feature_id": feature,
                        "max_staleness_calendar_days": int(maximum),
                        "action": "retain value with explicit staleness; no imputation",
                    }
                )
    quality: dict[str, Any] = {
        "schema_version": "1.0",
        "status": "CERTIFIED",
        "contract_version": contract_version,
        "registry_version": registry.registry_version,
        "period_start": registry.period_start.isoformat(),
        "period_end": registry.period_end.isoformat(),
        "summary": {
            "rows": len(panel),
            "columns": len(panel.columns),
            "tickers": int(panel["ticker"].nunique()),
            "sessions": int(panel["decision_date"].nunique()),
            "valid_targets": int(panel["target_is_valid"].sum()),
            "invalid_targets": int((~panel["target_is_valid"]).sum()),
            "macro_series": len(macro_coverage),
            "fundamental_features": len(fundamental_coverage),
        },
        "invariants": gates,
        "macro_coverage": macro_coverage,
        "fundamental_coverage": fundamental_coverage,
        "ticker_coverage": ticker_coverage,
        "split_coverage": split_coverage,
        "target_invalid_reasons": panel.loc[~panel["target_is_valid"], "target_invalid_reason"]
        .value_counts()
        .sort_index()
        .to_dict(),
        "warnings": {
            "latest_vintage_macro": (
                "Macro availability is release-aware latest-vintage, not strict historical PIT."
            ),
            "long_fundamental_staleness": staleness_warnings,
        },
    }

    output_root.mkdir(parents=True, exist_ok=True)
    sample_path = _absolute(registry.output.sample)
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".panel-original-", dir=output_root) as temp:
        temporary = Path(temp)
        panel_path = temporary / registry.output.panel
        panel.to_parquet(panel_path, index=False)
        dictionary_path = temporary / registry.output.column_dictionary
        dictionary_path.write_text(
            json.dumps(dictionary, indent=2, sort_keys=True, default=str) + "\n",
            encoding="utf-8",
        )
        quality_path = temporary / registry.output.quality
        quality_path.write_text(
            json.dumps(quality, indent=2, sort_keys=True, default=str) + "\n",
            encoding="utf-8",
        )
        files = {
            registry.output.panel: {
                "path": registry.output.panel,
                "rows": len(panel),
                "columns": len(panel.columns),
                "sha256": _file_sha256(panel_path),
            },
            registry.output.quality: {
                "path": registry.output.quality,
                "sha256": _file_sha256(quality_path),
            },
            registry.output.column_dictionary: {
                "path": registry.output.column_dictionary,
                "sha256": _file_sha256(dictionary_path),
            },
        }
        run_identity = {
            "registry": panel_registry_hash(registry),
            "inputs": input_hashes,
            "panel": files[registry.output.panel]["sha256"],
        }
        manifest: dict[str, Any] = {
            "schema_version": "1.0",
            "status": "CERTIFIED",
            "run_id": f"original-panel-{_canonical_hash(run_identity)[:16]}",
            "contract_version": contract_version,
            "project_config_hash": project_config_hash,
            "registry_version": registry.registry_version,
            "registry_hash": panel_registry_hash(registry),
            "period_start": registry.period_start.isoformat(),
            "period_end": registry.period_end.isoformat(),
            "layout": "wide",
            "primary_key": ["decision_date", "ticker"],
            "input_hashes": input_hashes,
            "files": {**files, registry.output.manifest: {"path": registry.output.manifest}},
        }
        manifest_path = temporary / registry.output.manifest
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        for name, destination in output_paths.items():
            source_name = registry.output.model_dump()[name]
            os.replace(temporary / source_name, destination)

    sample_columns = [
        "decision_date",
        "decision_timestamp",
        "ticker",
        "cik",
        "sector",
        "split",
        "target_is_valid",
        "target_invalid_reason",
        "future_realized_volatility_20d",
        "future_total_return_20d",
        "macro_core_cpi__value",
        "macro_core_cpi__observed_mask",
        "macro_core_cpi__release_flag",
        "fundamental_assets__value",
        "fundamental_assets__observed_mask",
        "fundamental_assets__filing_flag",
    ]
    sample = pd.concat(
        [group.head(1) for _, group in panel.groupby("ticker", sort=True)]
        + [group.tail(1) for _, group in panel.groupby("ticker", sort=True)],
        ignore_index=True,
    )[sample_columns]
    sample.to_csv(sample_path, index=False, lineterminator="\n")
    return PanelBuildResult(panel, quality, manifest, dictionary, sample)
