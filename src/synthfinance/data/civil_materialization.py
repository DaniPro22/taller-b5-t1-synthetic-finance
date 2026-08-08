"""Civil-daily generator windows and explicit conditioning/anchor semantics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from synthfinance.constraints.base import Anchor, ConstraintType
from synthfinance.constraints.registry import load_constraint_registry
from synthfinance.data.splits import load_split_config
from synthfinance.data.transformations import canonical_hash, file_sha256
from synthfinance.models.contracts import CalendarId, GenerationMode, WindowBatch
from synthfinance.models.materialization import load_feature_schema
from synthfinance.settings import PROJECT_ROOT


class CivilMaterializationError(RuntimeError):
    """Raised when a civil window or its official contexts are inconsistent."""


CIVIL_INDEX_SEMANTIC_COLUMNS = (
    "ticker",
    "sector",
    "split",
    "start_date",
    "end_date",
    "lookback_days",
    "stride_days",
)


def civil_index_semantic_hash(frame: pd.DataFrame) -> str:
    """Hash canonical window geometry, excluding Parquet and lineage metadata."""
    missing = set(CIVIL_INDEX_SEMANTIC_COLUMNS).difference(frame.columns)
    if missing:
        raise CivilMaterializationError(f"civil index lacks semantic columns: {sorted(missing)}")
    canonical = frame.loc[:, CIVIL_INDEX_SEMANTIC_COLUMNS].copy()
    for column in ("start_date", "end_date"):
        canonical[column] = pd.to_datetime(canonical[column]).dt.strftime("%Y-%m-%d")
    canonical = canonical.sort_values(list(CIVIL_INDEX_SEMANTIC_COLUMNS), kind="stable")
    rows = canonical.astype(object).where(pd.notna(canonical), None).values.tolist()
    return canonical_hash(
        {
            "schema_version": "civil_window_geometry_v1",
            "columns": list(CIVIL_INDEX_SEMANTIC_COLUMNS),
            "rows": rows,
        }
    )


@dataclass(frozen=True)
class AggregateConstraintContext:
    feature_index: int
    variable_id: str
    period_start: date
    period_end: date
    value: float
    available_at_ts: pd.Timestamp
    constraint_type: ConstraintType
    anchor_id: str
    lineage: str

    def as_anchor(self) -> Anchor:
        return Anchor(
            value=self.value,
            available_at_ts=self.available_at_ts,
            reference_start=self.period_start,
            reference_end=self.period_end,
            anchor_id=self.anchor_id,
        )


@dataclass(frozen=True)
class CivilMaterializedBatch:
    """WindowBatch plus Phase-10 masks that do not alter contract 2.0.0."""

    batch: WindowBatch
    anchor_mask: np.ndarray
    generation_mask: np.ndarray
    market_new_observation_flag: np.ndarray
    aggregate_contexts: tuple[tuple[AggregateConstraintContext, ...], ...]
    point_anchors: tuple[tuple[tuple[Anchor, ...], ...], ...]

    def __post_init__(self) -> None:
        b, t, _ = self.batch.shape
        generated = len(self.batch.generated_feature_names)
        if self.anchor_mask.shape != (b, t, generated):
            raise CivilMaterializationError("anchor_mask must have shape [B,T,25]")
        if self.generation_mask.shape != (b, t, generated):
            raise CivilMaterializationError("generation_mask must have shape [B,T,25]")
        if self.market_new_observation_flag.shape != (b, t, 3):
            raise CivilMaterializationError("market_new_observation_flag must have shape [B,T,3]")
        if (
            not np.isin(self.anchor_mask, (0, 1)).all()
            or not np.isin(self.generation_mask, (0, 1)).all()
        ):
            raise CivilMaterializationError("anchor and generation masks must be binary")
        if np.any((self.anchor_mask == 1) & (self.generation_mask == 1)):
            raise CivilMaterializationError("point anchors cannot be generated")
        if len(self.aggregate_contexts) != b or len(self.point_anchors) != b:
            raise CivilMaterializationError("official contexts require one entry per window")

    @property
    def conditioning_observed_mask(self) -> np.ndarray:
        return self.batch.observed_mask

    @property
    def applicable_mask(self) -> np.ndarray:
        return self.batch.applicable_mask


def _read_yaml(path: Path) -> dict[str, Any]:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise CivilMaterializationError(f"configuration is not a mapping: {path}")
    return payload


def build_civil_window_index(
    *,
    tickers: pd.DataFrame,
    split_config_path: Path,
    decision_calendar: pd.DataFrame,
    start_date: date,
    end_date: date,
    input_hash: str,
    config_hash: str,
    lookback_days: int = 365,
    stride_days: int = 28,
) -> pd.DataFrame:
    """Build deterministic 365-day windows after each split's market embargo."""

    if lookback_days != 365 or stride_days != 28:
        raise CivilMaterializationError("ADR 0008 freezes 365 civil days and stride 28")
    split_config = load_split_config(split_config_path)
    calendar_column = "session_date" if "session_date" in decision_calendar else "date"
    calendar_dates = pd.to_datetime(decision_calendar[calendar_column], utc=True).dt.date
    ranges = {
        "train": (split_config.train_start, split_config.train_end),
        "validation": (split_config.validation_start, split_config.validation_end),
        "test": (split_config.test_start, split_config.test_end),
    }
    rows: list[dict[str, Any]] = []
    identities = tickers[["ticker", "sector"]].drop_duplicates().sort_values("ticker")
    for split, (raw_start, raw_end) in ranges.items():
        first = max(start_date, raw_start)
        last = min(end_date, raw_end)
        if split != "train":
            sessions = sorted(item for item in calendar_dates if raw_start <= item <= raw_end)
            if len(sessions) < split_config.embargo_sessions:
                raise CivilMaterializationError(f"not enough {split} sessions for embargo")
            first = max(first, sessions[split_config.embargo_sessions - 1] + timedelta(days=1))
        days = pd.date_range(first, last, freq="D") if first <= last else pd.DatetimeIndex([])
        for identity in identities.itertuples(index=False):
            for offset in range(0, len(days) - lookback_days + 1, stride_days):
                window = days[offset : offset + lookback_days]
                payload = {
                    "ticker": identity.ticker,
                    "sector": identity.sector,
                    "split": split,
                    "start": str(window[0].date()),
                    "end": str(window[-1].date()),
                    "lookback_days": lookback_days,
                    "stride_days": stride_days,
                }
                rows.append(
                    {
                        "window_id": canonical_hash(payload)[:24],
                        "ticker": str(identity.ticker),
                        "sector": str(identity.sector),
                        "split": split,
                        "start_date": window[0].date(),
                        "end_date": window[-1].date(),
                        "lookback_days": lookback_days,
                        "stride_days": stride_days,
                        "input_hash": input_hash,
                        "config_hash": config_hash,
                        "lineage": "civil calendar + frozen splits + 20-session boundary embargo",
                    }
                )
    result = pd.DataFrame(rows)
    if result.empty or result["window_id"].duplicated().any():
        raise CivilMaterializationError("civil index is empty or has duplicate window ids")
    for row in result.itertuples(index=False):
        if (row.end_date - row.start_date).days + 1 != 365:
            raise CivilMaterializationError("civil window is not exactly 365 consecutive days")
    return result


def _parameter_map(state: dict[str, Any]) -> dict[tuple[str | None, str], dict[str, Any]]:
    return {(item.get("ticker"), item["feature_id"]): item for item in state["parameters"]}


def _scale_value(value: float, variable_id: str, ticker: str | None, parameters: dict) -> float:
    item = parameters.get((ticker, variable_id)) or parameters.get((None, variable_id))
    if item is None:
        raise CivilMaterializationError(f"missing transform state for {ticker}:{variable_id}")
    if item["semantic_transform"] == "log1p":
        semantic = np.log1p(value)
    elif item["semantic_transform"] == "asinh":
        semantic = np.arcsinh(value)
    else:
        semantic = value
    return float((semantic - item["median"]) / item["scale"])


def _market_context_metadata(
    civil_timestamps: pd.DatetimeIndex, decision_timestamps: pd.Series
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Describe a backward as-of market carry without inventing a new return."""
    decisions = pd.to_datetime(decision_timestamps, utc=True)
    known = decisions.notna().to_numpy()
    civil_dates = np.asarray(civil_timestamps.date)
    decision_dates = decisions.dt.date.to_numpy()
    is_new = known & (decision_dates == civil_dates)
    staleness = np.zeros(len(civil_timestamps), dtype="float32")
    for index in np.flatnonzero(known):
        staleness[index] = float((civil_dates[index] - decision_dates[index]).days)
    return known, is_new, staleness


def _official_rows(
    macro: pd.DataFrame,
    fundamentals: pd.DataFrame,
    variable_id: str,
    ticker: str,
    domain: str,
) -> pd.DataFrame:
    if domain == "macro":
        frame = macro.loc[macro["series_id"].eq(variable_id)].copy()
        frame["period_start"] = pd.to_datetime(frame["reference_start"]).dt.date
        frame["period_end"] = pd.to_datetime(frame["reference_end"]).dt.date
        frame["event_id"] = frame.apply(
            lambda row: canonical_hash(
                [variable_id, row["period_start"], row["period_end"], row["available_at_ts"]]
            )[:24],
            axis=1,
        )
        frame["event_lineage"] = frame["request_lineage_json"].astype(str)
        return frame
    frame = fundamentals.loc[
        fundamentals["ticker"].eq(ticker) & fundamentals["feature_id"].eq(variable_id)
    ].copy()
    frame["period_start"] = pd.to_datetime(frame["period_start"]).dt.date
    frame["period_end"] = pd.to_datetime(frame["period_end"]).dt.date
    frame["period_start"] = frame["period_start"].fillna(frame["period_end"])
    frame["period_start"] = frame["period_start"].map(lambda value: pd.Timestamp(value).date())
    frame["period_end"] = frame["period_end"].map(lambda value: pd.Timestamp(value).date())
    frame["event_id"] = (
        frame["accession_number"].astype(str) + ":" + frame["version_number"].astype(str)
    )
    frame["event_lineage"] = frame["lineage"].astype(str)
    return frame


def materialize_civil_windows(
    *,
    transformed_panel: pd.DataFrame,
    civil_index: pd.DataFrame,
    macro_native: pd.DataFrame,
    fundamentals_native: pd.DataFrame,
    transform_state: dict[str, Any],
    source_manifest_hash: str,
    mode: GenerationMode,
    max_windows: int | None = None,
) -> CivilMaterializedBatch:
    """Materialize a contract-2.0 WindowBatch and separate official contexts."""

    chosen = civil_index.sort_values(["split", "ticker", "start_date"], kind="stable")
    if max_windows is not None:
        chosen = chosen.head(max_windows)
    if chosen.empty:
        raise CivilMaterializationError("no civil windows selected")
    if chosen["split"].nunique() != 1:
        raise CivilMaterializationError("one WindowBatch cannot mix splits")
    feature_contract = load_feature_schema()
    macro_registry, fundamental_registry = load_constraint_registry()
    specs = {
        **{item.variable_id: item for item in macro_registry.specs()},
        **{item.variable_id: item for item in fundamental_registry.specs()},
    }
    macro = macro_native.copy()
    fundamentals = fundamentals_native.copy()
    macro["available_at_ts"] = pd.to_datetime(macro["available_at_ts"], utc=True)
    fundamentals["available_at_ts"] = pd.to_datetime(fundamentals["available_at_ts"], utc=True)
    parameters = _parameter_map(transform_state)
    value_rows: list[np.ndarray] = []
    observed_rows: list[np.ndarray] = []
    applicable_rows: list[np.ndarray] = []
    staleness_rows: list[np.ndarray] = []
    event_rows: list[np.ndarray] = []
    timestamp_rows: list[np.ndarray] = []
    anchor_rows: list[np.ndarray] = []
    generation_rows: list[np.ndarray] = []
    market_flag_rows: list[np.ndarray] = []
    aggregate_rows: list[tuple[AggregateConstraintContext, ...]] = []
    point_rows: list[tuple[tuple[Anchor, ...], ...]] = []
    lineage: list[dict[str, Any]] = []
    for window in chosen.itertuples(index=False):
        dates = pd.date_range(window.start_date, window.end_date, freq="D", tz="UTC")
        civil_ts = dates + pd.Timedelta(hours=23, minutes=59, seconds=59)
        ticker_panel = transformed_panel.loc[transformed_panel["ticker"].eq(window.ticker)].copy()
        ticker_panel["decision_timestamp"] = pd.to_datetime(
            ticker_panel["decision_timestamp"], utc=True
        )
        left = pd.DataFrame({"civil_timestamp": civil_ts})
        aligned = pd.merge_asof(
            left,
            ticker_panel.sort_values("decision_timestamp"),
            left_on="civil_timestamp",
            right_on="decision_timestamp",
            direction="backward",
        )
        values = np.zeros((365, 28), dtype="float32")
        observed = np.zeros((365, 28), dtype="int8")
        applicable = np.ones((365, 28), dtype="int8")
        staleness = np.zeros((365, 28), dtype="float32")
        events = np.zeros((365, 28), dtype="int8")
        anchor_mask = np.zeros((365, 25), dtype="int8")
        generation_mask = np.zeros((365, 25), dtype="int8")
        market_new = np.zeros((365, 3), dtype="int8")
        as_of = civil_ts[-1]
        window_aggregates: list[AggregateConstraintContext] = []
        window_points: list[tuple[Anchor, ...]] = []
        for feature_index, feature_name in enumerate(feature_contract.input_feature_names):
            if feature_name in aligned:
                values[:, feature_index] = (
                    pd.to_numeric(aligned[feature_name], errors="coerce")
                    .fillna(0)
                    .to_numpy("float32")
                )
            prefix = feature_name.removesuffix("__scaled")
            observed_column = f"{prefix}__observed_mask"
            stale_column = f"{prefix}__staleness_calendar_days"
            if observed_column in aligned:
                observed[:, feature_index] = (
                    pd.to_numeric(aligned[observed_column], errors="coerce")
                    .fillna(0)
                    .to_numpy("int8")
                )
            if stale_column in aligned:
                staleness[:, feature_index] = (
                    pd.to_numeric(aligned[stale_column], errors="coerce")
                    .fillna(0)
                    .to_numpy("float32")
                )
            if feature_index >= 25:
                known, actual_session, market_staleness = _market_context_metadata(
                    civil_ts, aligned["decision_timestamp"]
                )
                observed[:, feature_index] = known.astype("int8")
                market_new[:, feature_index - 25] = actual_session.astype("int8")
                events[:, feature_index] = actual_session.astype("int8")
                staleness[:, feature_index] = market_staleness
                values[~known, feature_index] = 0
                continue
            domain = "macro" if feature_name.startswith("macro_") else "fundamentals"
            variable_id = (
                feature_name.split("__", 1)[0].removeprefix("macro_").removeprefix("fundamental_")
            )
            spec = specs[variable_id]
            if domain == "macro" and spec.domain == "macro":
                scope = macro.loc[macro["series_id"].eq(variable_id), "sector_scope"]
                if not scope.empty and scope.iloc[0] not in {"global", window.sector}:
                    applicable[:, feature_index] = 0
            if not applicable[:, feature_index].any():
                window_points.append(())
                continue
            official = _official_rows(
                macro, fundamentals, variable_id, window.ticker, domain
            ).sort_values(["period_end", "available_at_ts"], kind="stable")
            if mode is GenerationMode.CAUSAL:
                official = official.loc[official["available_at_ts"].le(as_of)]
            anchors: list[Anchor] = []
            for row in official.itertuples(index=False):
                if row.period_end < window.start_date or row.period_start > window.end_date:
                    continue
                anchor = Anchor(
                    value=float(row.value),
                    available_at_ts=pd.Timestamp(row.available_at_ts),
                    reference_start=max(row.period_start, window.start_date),
                    reference_end=min(row.period_end, window.end_date),
                    anchor_id=str(row.event_id),
                )
                if spec.constraint_type in {
                    ConstraintType.STOCK_ENDPOINT,
                    ConstraintType.REFERENCE_VALUE,
                }:
                    if row.period_end in dates.date:
                        idx = int((pd.Timestamp(row.period_end, tz="UTC") - dates[0]).days)
                        anchor_mask[idx, feature_index] = 1
                        values[idx, feature_index] = _scale_value(
                            float(row.value),
                            variable_id,
                            window.ticker if domain == "fundamentals" else None,
                            parameters,
                        )
                        observed[idx, feature_index] = 1
                        anchors.append(anchor)
                else:
                    if row.period_start < window.start_date or row.period_end > window.end_date:
                        continue
                    window_aggregates.append(
                        AggregateConstraintContext(
                            feature_index=feature_index,
                            variable_id=variable_id,
                            period_start=anchor.reference_start,
                            period_end=anchor.reference_end,
                            value=float(row.value),
                            available_at_ts=pd.Timestamp(row.available_at_ts),
                            constraint_type=spec.constraint_type,
                            anchor_id=str(row.event_id),
                            lineage=str(row.event_lineage),
                        )
                    )
            window_points.append(tuple(anchors))
            if spec.constraint_type in {
                ConstraintType.STOCK_ENDPOINT,
                ConstraintType.REFERENCE_VALUE,
            }:
                generation_mask[:, feature_index] = (
                    (applicable[:, feature_index] == 1) & (anchor_mask[:, feature_index] == 0)
                ).astype("int8")
            else:
                generation_mask[:, feature_index] = applicable[:, feature_index]
        value_rows.append(values)
        observed_rows.append(observed)
        applicable_rows.append(applicable)
        staleness_rows.append(staleness)
        event_rows.append(events)
        timestamp_rows.append(civil_ts.to_numpy(dtype="datetime64[ns]"))
        anchor_rows.append(anchor_mask)
        generation_rows.append(generation_mask)
        market_flag_rows.append(market_new)
        aggregate_rows.append(tuple(window_aggregates))
        point_rows.append(tuple(window_points))
        lineage.append(
            {
                "window_id": window.window_id,
                "civil_materialization": "native official events + asof conditioning",
                "mode": mode.value,
                "as_of_timestamp": as_of.isoformat(),
            }
        )
    split_value = str(chosen.iloc[0]["split"])
    from synthfinance.data.schemas import SplitName

    batch = WindowBatch(
        values=np.stack(value_rows),
        observed_mask=np.stack(observed_rows),
        applicable_mask=np.stack(applicable_rows),
        staleness=np.stack(staleness_rows),
        event_flags=np.stack(event_rows),
        timestamps=np.stack(timestamp_rows),
        window_ids=tuple(chosen["window_id"].astype(str)),
        ticker=tuple(chosen["ticker"].astype(str)),
        sector=tuple(chosen["sector"].astype(str)),
        split=SplitName(split_value),
        calendar_id=CalendarId.CIVIL_DAILY,
        mode=mode,
        input_feature_names=feature_contract.input_feature_names,
        conditioning_feature_names=feature_contract.conditioning_feature_names,
        generated_feature_names=feature_contract.generated_feature_names,
        input_feature_schema_hash=feature_contract.input_feature_schema_hash,
        generated_feature_schema_hash=feature_contract.generated_feature_schema_hash,
        generated_feature_indices=feature_contract.generated_feature_indices,
        input_feature_calendar_ids=feature_contract.input_feature_calendar_ids,
        source_manifest_hash=source_manifest_hash,
        modality_indices=feature_contract.modality_indices,
        lineage=tuple(lineage),
    )
    return CivilMaterializedBatch(
        batch=batch,
        anchor_mask=np.stack(anchor_rows).astype("int8"),
        generation_mask=np.stack(generation_rows).astype("int8"),
        market_new_observation_flag=np.stack(market_flag_rows).astype("int8"),
        aggregate_contexts=tuple(aggregate_rows),
        point_anchors=tuple(point_rows),
    )


def build_civil_index_artifact(config_path: Path) -> pd.DataFrame:
    """Build the local ignored index while proving the XNYS index is untouched."""

    config = _read_yaml(config_path)
    window = config["window"]
    panel_path = PROJECT_ROOT / "data/processed/transforms/panel_transformed.parquet"
    calendar_path = PROJECT_ROOT / "data/processed/market/native/decision_calendar_nyse.parquet"
    old_index = PROJECT_ROOT / "data/processed/windows/generative_window_index.parquet"
    old_hash_before = file_sha256(old_index)
    split_path = PROJECT_ROOT / "configs/splits/default.yaml"
    split_payload = _read_yaml(split_path)
    window_config_hash = canonical_hash(
        {
            "calendar_id": config["calendar_id"],
            "window": {
                "lookback_days": int(window["lookback_days"]),
                "stride_days": int(window["stride_days"]),
                "padding": window["padding"],
                "incomplete": window["incomplete"],
            },
            "coverage": {"start": "2010-01-01", "end": "2026-01-23"},
            "splits": split_payload,
        }
    )
    panel = pd.read_parquet(panel_path, columns=["ticker", "sector"])
    calendar = pd.read_parquet(calendar_path)
    index = build_civil_window_index(
        tickers=panel,
        split_config_path=split_path,
        decision_calendar=calendar,
        start_date=date(2010, 1, 1),
        end_date=date(2026, 1, 23),
        input_hash=file_sha256(panel_path),
        config_hash=window_config_hash,
        lookback_days=int(window["lookback_days"]),
        stride_days=int(window["stride_days"]),
    )
    output = PROJECT_ROOT / window["output_index"]
    output.parent.mkdir(parents=True, exist_ok=True)
    index.to_parquet(output, index=False)
    if file_sha256(old_index) != old_hash_before:
        raise CivilMaterializationError("the frozen 252-session index changed")
    return index
