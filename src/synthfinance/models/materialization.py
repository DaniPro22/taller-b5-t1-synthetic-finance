"""Common deterministic materializer consuming frozen Phase 7 artifacts."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from synthfinance.data.schemas import SplitName
from synthfinance.models.contracts import (
    CalendarId,
    GenerationMode,
    ModelContractError,
    WindowBatch,
    feature_schema_hash,
)
from synthfinance.models.registry import DEFAULT_MODEL_CONTRACT_PATH


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class FeatureContract:
    input_feature_names: tuple[str, ...]
    conditioning_feature_names: tuple[str, ...]
    generated_feature_names: tuple[str, ...]
    input_feature_schema_hash: str
    generated_feature_schema_hash: str
    generated_feature_indices: tuple[int, ...]
    input_feature_calendar_ids: tuple[CalendarId, ...]
    modality_indices: dict[str, tuple[int, ...]]


def load_feature_schema(path: Path = DEFAULT_MODEL_CONTRACT_PATH) -> FeatureContract:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    input_schema = payload.get("input_feature_schema", {})
    entries = input_schema.get("features", [])
    names = tuple(str(entry["name"]) for entry in entries)
    if not names or len(names) != len(set(names)):
        raise ModelContractError("configured feature order is empty or duplicated")
    digest = feature_schema_hash(names)
    if digest != input_schema.get("hash"):
        raise ModelContractError("configured input feature schema hash is invalid")
    modalities = {
        modality: tuple(
            index for index, entry in enumerate(entries) if entry.get("modality") == modality
        )
        for modality in ("macro", "fundamentals", "market")
    }
    if sum(len(indices) for indices in modalities.values()) != len(names):
        raise ModelContractError("every feature needs one supported modality")
    conditioning = tuple(
        str(name)
        for name in payload.get("conditioning_feature_schema", {}).get("feature_names", [])
    )
    generated_schema = payload.get("generated_feature_schema", {})
    generated = tuple(str(name) for name in generated_schema.get("feature_names", []))
    generated_indices = tuple(
        int(index) for index in generated_schema.get("generated_feature_indices", [])
    )
    generated_hash = feature_schema_hash(generated)
    if conditioning != names:
        raise ModelContractError("conditioning feature order must match all model inputs")
    if feature_schema_hash(conditioning) != payload["conditioning_feature_schema"].get("hash"):
        raise ModelContractError("configured conditioning feature schema hash is invalid")
    if generated_hash != generated_schema.get("hash"):
        raise ModelContractError("configured generated feature schema hash is invalid")
    if tuple(names[index] for index in generated_indices) != generated:
        raise ModelContractError("generated feature indices do not map input order to output order")
    if len(generated) != 25 or any(name.startswith("market_") for name in generated):
        raise ModelContractError("generated schema must contain only 15 macro and 10 fundamentals")
    source_calendars = payload.get("conditioning_feature_schema", {}).get(
        "source_calendar_by_modality", {}
    )
    input_calendars = tuple(CalendarId(source_calendars[entry["modality"]]) for entry in entries)
    return FeatureContract(
        input_feature_names=names,
        conditioning_feature_names=conditioning,
        generated_feature_names=generated,
        input_feature_schema_hash=digest,
        generated_feature_schema_hash=generated_hash,
        generated_feature_indices=generated_indices,
        input_feature_calendar_ids=input_calendars,
        modality_indices=modalities,
    )


def _source_column(feature: str, suffix: str) -> str:
    base = feature.removesuffix("__scaled")
    return f"{base}__{suffix}"


def _context_array(
    frame: pd.DataFrame,
    features: tuple[str, ...],
    *,
    suffix: str,
    market_default: float,
    dtype: str,
) -> np.ndarray:
    columns: list[np.ndarray] = []
    for feature in features:
        column = _source_column(feature, suffix)
        if column in frame:
            values = frame[column].to_numpy()
        elif feature.startswith("market_"):
            values = np.full(len(frame), market_default)
        else:
            raise ModelContractError(f"panel lacks required context column: {column}")
        columns.append(np.asarray(values, dtype=dtype))
    return np.column_stack(columns)


def _event_array(frame: pd.DataFrame, features: tuple[str, ...]) -> np.ndarray:
    columns: list[np.ndarray] = []
    for feature in features:
        if feature.startswith("macro_"):
            column = _source_column(feature, "release_flag")
            if column not in frame:
                raise ModelContractError(f"panel lacks required event column: {column}")
            values = frame[column]
        elif feature.startswith("fundamental_"):
            column = _source_column(feature, "filing_flag")
            if column not in frame:
                raise ModelContractError(f"panel lacks required event column: {column}")
            values = frame[column]
        else:
            values = np.zeros(len(frame))
        columns.append(np.asarray(values, dtype="int8"))
    return np.column_stack(columns)


def materialize_windows(
    panel: pd.DataFrame,
    window_index: pd.DataFrame,
    *,
    source_manifest_hash: str,
    calendar_id: CalendarId,
    mode: GenerationMode,
    contract_path: Path = DEFAULT_MODEL_CONTRACT_PATH,
    for_fit: bool = False,
) -> WindowBatch:
    """Materialize existing row indices without rebuilding or sorting Phase 7 data."""

    feature_contract = load_feature_schema(contract_path)
    features = feature_contract.input_feature_names
    required_panel = {"ticker", "sector", "split", "decision_date", *features}
    required_index = {
        "window_id",
        "ticker",
        "split",
        "start_row",
        "end_row",
        "lookback_sessions",
        "input_hash",
    }
    if missing := sorted(required_panel - set(panel)):
        raise ModelContractError(f"panel lacks materialization columns: {missing}")
    if missing := sorted(required_index - set(window_index)):
        raise ModelContractError(f"window index lacks contract columns: {missing}")
    if window_index.empty:
        raise ModelContractError("cannot materialize an empty window index")
    split_values = set(window_index["split"].astype(str))
    if len(split_values) != 1:
        raise ModelContractError("one WindowBatch cannot mix splits")
    split = SplitName(next(iter(split_values)))
    if for_fit and split is SplitName.TEST:
        raise ModelContractError("fit materialization cannot load test")
    input_hashes = set(window_index["input_hash"].astype(str))
    if len(input_hashes) != 1 or next(iter(input_hashes)) != source_manifest_hash:
        raise ModelContractError(
            "window index input hash differs from supplied panel manifest hash"
        )

    # Phase 7 defines source_row after this exact stable canonical ordering.
    # This interprets the persisted index; it does not rebuild window bounds.
    ordered_panel = panel.sort_values(["ticker", "decision_date"], kind="stable").reset_index(
        drop=True
    )
    values_rows: list[np.ndarray] = []
    observed_rows: list[np.ndarray] = []
    applicable_rows: list[np.ndarray] = []
    staleness_rows: list[np.ndarray] = []
    event_rows: list[np.ndarray] = []
    timestamp_rows: list[np.ndarray] = []
    window_ids: list[str] = []
    tickers: list[str] = []
    sectors: list[str] = []
    lineage: list[dict[str, Any]] = []
    expected_steps: int | None = None
    timestamp_column = "decision_timestamp" if calendar_id is CalendarId.XNYS else "timestamp"
    if timestamp_column not in panel:
        raise ModelContractError(
            f"{calendar_id.value} materialization requires panel column {timestamp_column}"
        )
    for row in window_index.itertuples(index=False):
        start_row = int(row.start_row)
        end_row = int(row.end_row)
        if start_row < 0 or end_row < start_row or end_row >= len(ordered_panel):
            raise ModelContractError("window row bounds are invalid")
        frame = ordered_panel.iloc[start_row : end_row + 1]
        steps = int(row.lookback_sessions)
        if len(frame) != steps:
            raise ModelContractError("window index is non-contiguous or has wrong lookback")
        if expected_steps is None:
            expected_steps = steps
        elif steps != expected_steps:
            raise ModelContractError("one WindowBatch cannot mix time lengths")
        if not frame["ticker"].eq(str(row.ticker)).all():
            raise ModelContractError("window row bounds cross ticker identity")
        if not frame["split"].astype(str).eq(str(row.split)).all():
            raise ModelContractError("window row bounds cross chronological splits")
        values_rows.append(frame.loc[:, features].to_numpy(dtype="float32"))
        observed_rows.append(
            _context_array(frame, features, suffix="observed_mask", market_default=1, dtype="int8")
        )
        applicable_rows.append(
            _context_array(
                frame, features, suffix="applicable_mask", market_default=1, dtype="int8"
            )
        )
        staleness_rows.append(
            _context_array(
                frame,
                features,
                suffix="staleness_calendar_days",
                market_default=0,
                dtype="float32",
            )
        )
        event_rows.append(_event_array(frame, features))
        timestamps = pd.to_datetime(frame[timestamp_column], utc=True).to_numpy(
            dtype="datetime64[ns]"
        )
        timestamp_rows.append(timestamps)
        window_ids.append(str(row.window_id))
        tickers.append(str(row.ticker))
        sectors.append(str(frame["sector"].iloc[0]))
        lineage.append(
            {
                "window_id": str(row.window_id),
                "start_row": start_row,
                "end_row": end_row,
                "source_manifest_hash": source_manifest_hash,
                "calendar_id": calendar_id.value,
                "mode": mode.value,
            }
        )
    return WindowBatch(
        values=np.stack(values_rows).astype("float32"),
        observed_mask=np.stack(observed_rows).astype("int8"),
        applicable_mask=np.stack(applicable_rows).astype("int8"),
        staleness=np.stack(staleness_rows).astype("float32"),
        event_flags=np.stack(event_rows).astype("int8"),
        timestamps=np.stack(timestamp_rows).astype("datetime64[ns]"),
        window_ids=tuple(window_ids),
        ticker=tuple(tickers),
        sector=tuple(sectors),
        split=split,
        calendar_id=calendar_id,
        mode=mode,
        input_feature_names=features,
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


def align_civil_to_market(
    civil: pd.DataFrame,
    market_timestamps: pd.Series,
    *,
    timestamp_column: str = "timestamp",
) -> pd.DataFrame:
    """Common backward as-of alignment; never exposes a future civil state."""

    if timestamp_column not in civil:
        raise ModelContractError(f"civil frame lacks {timestamp_column}")
    left = pd.DataFrame({"market_timestamp": pd.to_datetime(market_timestamps, utc=True)})
    left["_order"] = range(len(left))
    right = civil.copy()
    right[timestamp_column] = pd.to_datetime(right[timestamp_column], utc=True)
    result = pd.merge_asof(
        left.sort_values("market_timestamp"),
        right.sort_values(timestamp_column),
        left_on="market_timestamp",
        right_on=timestamp_column,
        direction="backward",
        allow_exact_matches=True,
    ).sort_values("_order")
    known = result[timestamp_column].notna()
    if (result.loc[known, timestamp_column] > result.loc[known, "market_timestamp"]).any():
        raise ModelContractError("civil-to-market alignment introduced a future value")
    return result.drop(columns="_order").reset_index(drop=True)


def align_market_to_civil(
    market: pd.DataFrame,
    civil_timestamps: pd.Series,
    *,
    value_column: str,
    observed_mask_column: str,
    timestamp_column: str = "market_timestamp",
) -> pd.DataFrame:
    """Carry each market feature's last valid observation onto civil time."""

    required = {timestamp_column, value_column, observed_mask_column}
    if missing := sorted(required - set(market)):
        raise ModelContractError(f"market frame lacks carry columns: {missing}")
    left = pd.DataFrame({"civil_timestamp": pd.to_datetime(civil_timestamps, utc=True)})
    left["_order"] = range(len(left))
    right = market[[timestamp_column, value_column, observed_mask_column]].copy()
    right[timestamp_column] = pd.to_datetime(right[timestamp_column], utc=True)
    values = pd.to_numeric(right[value_column], errors="coerce")
    observed = pd.to_numeric(right[observed_mask_column], errors="coerce").eq(1)
    right = right.loc[observed & np.isfinite(values)].copy()
    right[value_column] = pd.to_numeric(right[value_column], errors="coerce")
    right[observed_mask_column] = np.int8(1)
    result = pd.merge_asof(
        left.sort_values("civil_timestamp"),
        right.sort_values(timestamp_column),
        left_on="civil_timestamp",
        right_on=timestamp_column,
        direction="backward",
        allow_exact_matches=True,
    ).sort_values("_order")
    known = result[timestamp_column].notna()
    if (result.loc[known, timestamp_column] > result.loc[known, "civil_timestamp"]).any():
        raise ModelContractError("market-to-civil alignment introduced a future return")
    civil_dates = result["civil_timestamp"].dt.normalize()
    source_dates = result[timestamp_column].dt.normalize()
    result[value_column] = pd.to_numeric(result[value_column], errors="coerce").fillna(0)
    result[observed_mask_column] = known.astype("int8")
    result["market_new_observation_flag"] = (known & source_dates.eq(civil_dates)).astype("int8")
    staleness = (civil_dates - source_dates).dt.days.where(known, 0)
    result["staleness_calendar_days"] = staleness.astype("float32")
    return result.drop(columns="_order").reset_index(drop=True)
