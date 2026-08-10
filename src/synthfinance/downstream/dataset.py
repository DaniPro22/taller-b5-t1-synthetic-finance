"""Filtered Parquet readers and lazy 60-session materialization."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.dataset as pads
import pyarrow.parquet as pq

from synthfinance.downstream.contracts import (
    AccessMode,
    DownstreamContractError,
    DownstreamFeatureSchema,
    ParquetMetadata,
    SplitAccessGuard,
    canonical_hash,
)
from synthfinance.models.contracts import feature_schema_hash


def parquet_metadata_only(path: Path, *, registered_rows: int | None = None) -> ParquetMetadata:
    """Read only footer/schema metadata; never materialize a row or column value."""

    metadata = pq.read_metadata(path)
    schema = pq.read_schema(path)
    columns = tuple(schema.names)
    return ParquetMetadata(
        path_name=path.name,
        columns=columns,
        structural_schema_hash=canonical_hash([(field.name, str(field.type)) for field in schema]),
        registered_rows=registered_rows if registered_rows is not None else metadata.num_rows,
    )


def read_filtered_parquet(
    path: Path,
    *,
    allowed_splits: Sequence[str] | None = None,
    mode: AccessMode = AccessMode.TRAIN_VALIDATION,
    columns: Sequence[str] | None = None,
    guard: SplitAccessGuard | None = None,
    sentinel: Callable[[str], None] | None = None,
) -> pd.DataFrame | ParquetMetadata:
    """Push a split predicate into PyArrow before any row materialization."""

    guard = guard or SplitAccessGuard()
    if mode == AccessMode.METADATA_ONLY:
        guard.validate_requested(allowed_splits, operation="metadata read", mode=mode)
        return parquet_metadata_only(path)
    selected = guard.validate_requested(allowed_splits, operation=f"read {path.name}", mode=mode)
    if sentinel is not None:
        for split in selected:
            sentinel(split)
    dataset = pads.dataset(path, format="parquet")
    if "split" not in dataset.schema.names:
        raise DownstreamContractError(f"{path.name} has no split column")
    table = dataset.to_table(
        columns=list(columns) if columns is not None else None,
        filter=pads.field("split").isin(list(selected)),
    )
    frame = table.to_pandas()
    if "split" not in frame.columns:
        raise DownstreamContractError("split must be materialized for the access guard")
    guard.validate_materialized(
        frame["split"].astype(str).unique(), selected, operation=f"read {path.name}"
    )
    return frame


def build_feature_schema_from_state(state: Mapping[str, object]) -> DownstreamFeatureSchema:
    """Build the canonical downstream schema from transform-state metadata only."""

    try:
        values = tuple(str(item) for item in state["model_value_columns"])  # type: ignore[index]
        model_inputs = tuple(
            str(item)
            for item in state["model_input_columns"]  # type: ignore[index]
        )
    except (KeyError, TypeError) as exc:
        raise DownstreamContractError(
            "transform state must define model_value_columns and model_input_columns"
        ) from exc
    if len(values) != 28:
        raise DownstreamContractError(f"expected 28 model values, found {len(values)}")
    if model_inputs[: len(values)] != values:
        raise DownstreamContractError(
            "model input columns must start with the 28 ordered model values"
        )
    generated = values[:25]
    if any(not item.startswith(("macro_", "fundamental_")) for item in generated):
        raise DownstreamContractError("first 25 values are not macro/fundamental features")
    if any(not item.startswith("market_") for item in values[25:]):
        raise DownstreamContractError("last three values are not market context")
    generated_masks = tuple(item.replace("__scaled", "__generated_mask") for item in generated)
    feature_names = model_inputs + generated_masks
    payload = {"version": "1.0.0", "feature_names": list(feature_names)}
    return DownstreamFeatureSchema(
        version="1.0.0",
        feature_names=feature_names,
        value_feature_names=values,
        generated_feature_names=generated,
        generated_mask_names=generated_masks,
        observed_mask_names=tuple(x for x in model_inputs if x.endswith("__observed_mask")),
        applicable_mask_names=tuple(x for x in model_inputs if x.endswith("__applicable_mask")),
        staleness_names=tuple(x for x in model_inputs if x.endswith("__staleness_calendar_days")),
        release_flag_names=tuple(x for x in model_inputs if x.endswith("__release_flag")),
        filing_flag_names=tuple(x for x in model_inputs if x.endswith("__filing_flag")),
        market_new_observation_flag_names=tuple(
            x for x in model_inputs if x.endswith("__market_new_observation_flag")
        ),
        semantic_schema_hash=canonical_hash(payload),
        # This is the generator-contract identity of the ordered 25 outputs.
        # It intentionally uses the same hash algorithm as the common model contract.
        generated_feature_schema_hash=feature_schema_hash(generated),
    )


def build_feature_schema(transform_state_path: Path) -> DownstreamFeatureSchema:
    state = json.loads(transform_state_path.read_text(encoding="utf-8"))
    return build_feature_schema_from_state(state)


def feature_set_indices(schema: DownstreamFeatureSchema) -> dict[str, tuple[int, ...]]:
    """Derive ablation channel mappings from the frozen schema, never positions."""

    lookup = {name: index for index, name in enumerate(schema.feature_names)}
    generated_values = tuple(lookup[name] for name in schema.generated_feature_names)
    generated_bases = tuple(
        name.removesuffix("__scaled") for name in schema.generated_feature_names
    )
    generated_full_block = tuple(
        index
        for index, name in enumerate(schema.feature_names)
        if any(
            name == f"{base}__scaled" or name.startswith(f"{base}__") for base in generated_bases
        )
    )
    market_values = tuple(
        lookup[name]
        for name in schema.value_feature_names
        if name not in schema.generated_feature_names
    )
    market_bases = tuple(
        name.removesuffix("__scaled")
        for name in schema.value_feature_names
        if name not in schema.generated_feature_names
    )
    market_context = tuple(
        index
        for index, name in enumerate(schema.feature_names)
        if any(name.startswith(f"{base}__") for base in market_bases) and index not in market_values
    )
    if len(generated_values) != 25 or len(market_values) != 3:
        raise DownstreamContractError(
            "feature-set mapping must contain 25 generated + 3 market values"
        )
    if set(generated_values) & set(market_values):
        raise DownstreamContractError("generated and market feature mappings overlap")
    return {
        "generated_values": generated_values,
        "generated_full_block": generated_full_block,
        "market_only": tuple(sorted((*market_values, *market_context))),
        "market_values": market_values,
    }


def apply_feature_set(
    values: np.ndarray, schema: DownstreamFeatureSchema, feature_set: str
) -> np.ndarray:
    """Apply the frozen original/market-only ablation without changing labels or metadata."""

    array = np.asarray(values, dtype=np.float32)
    if array.shape[-1] != schema.feature_count:
        raise DownstreamContractError("feature-set input does not match the frozen schema")
    if feature_set == "original_macro_fundamentals":
        return array.copy()
    if feature_set == "market_only":
        output = np.zeros_like(array)
        keep = feature_set_indices(schema)["market_only"]
        output[..., list(keep)] = array[..., list(keep)]
        return output
    if feature_set == "synthetic_macro_fundamentals":
        raise DownstreamContractError("synthetic feature set requires the guarded causal adapter")
    raise DownstreamContractError(f"unknown downstream feature set: {feature_set}")


@dataclass(frozen=True)
class WindowRecord:
    values: np.ndarray
    label_volatility: float
    label_return: float
    ticker: str
    sector: str
    split: str
    window_id: str
    decision_timestamp: pd.Timestamp


class DownstreamWindowStore:
    """Keep only train/validation rows and materialize one indexed window at a time."""

    def __init__(
        self,
        panel: pd.DataFrame,
        windows: pd.DataFrame,
        schema: DownstreamFeatureSchema,
        *,
        guard: SplitAccessGuard | None = None,
        allowed_splits: Sequence[str] = ("train", "validation"),
    ) -> None:
        self.guard = guard or SplitAccessGuard()
        self.allowed_splits = tuple(allowed_splits)
        self.guard.validate_materialized(
            panel["split"].unique(), self.allowed_splits, operation="window store panel"
        )
        self.guard.validate_materialized(
            windows["split"].unique(), self.allowed_splits, operation="window store index"
        )
        self.schema = schema
        self.windows = windows.reset_index(drop=True).copy()
        self._group_values: dict[tuple[str, str], np.ndarray] = {}
        self._group_sectors: dict[tuple[str, str], str] = {}
        self._date_positions: dict[tuple[str, str], dict[pd.Timestamp, int]] = {}
        self._window_cache: dict[int, WindowRecord] = {}
        self.session_dates = tuple(sorted(pd.to_datetime(panel["decision_date"]).dt.date.unique()))
        self.context_integrity = self._context_integrity(panel)
        for (ticker, split), group in panel.groupby(["ticker", "split"], sort=False):
            ordered = group.sort_values("decision_date").reset_index(drop=True)
            key = (str(ticker), str(split))
            self._group_values[key] = ordered.loc[
                :, list(self.schema.feature_names[:131])
            ].to_numpy(dtype=np.float32, copy=True)
            self._group_sectors[key] = str(ordered["sector"].iloc[0])
            self._date_positions[key] = {
                pd.Timestamp(value): index
                for index, value in enumerate(pd.to_datetime(ordered["decision_date"]))
            }
        for required in (
            "target_is_valid",
            "future_realized_volatility_20d",
            "future_total_return_20d",
        ):
            if required not in self.windows:
                raise DownstreamContractError(f"window index lacks {required}")
        if not self.windows["target_is_valid"].astype(bool).all():
            raise DownstreamContractError("downstream window endpoint must always be target-valid")

    def _context_integrity(self, panel: pd.DataFrame) -> dict[str, int]:
        nonbinary = 0
        for name in (*self.schema.observed_mask_names, *self.schema.applicable_mask_names):
            values = pd.to_numeric(panel[name], errors="coerce")
            nonbinary += int((~values.isin([0, 1])).sum())
        staleness_when_not_applicable = 0
        for staleness_name in self.schema.staleness_names:
            base = staleness_name.removesuffix("__staleness_calendar_days")
            applicable_name = f"{base}__applicable_mask"
            if applicable_name not in panel:
                continue
            staleness = pd.to_numeric(panel[staleness_name], errors="coerce").fillna(0.0)
            applicable = pd.to_numeric(panel[applicable_name], errors="coerce").fillna(0.0)
            staleness_when_not_applicable += int(((applicable == 0) & (staleness != 0)).sum())
        return {
            "nonbinary_masks": nonbinary,
            "nonzero_staleness_when_not_applicable": staleness_when_not_applicable,
        }

    def subset_indices(self, split: str) -> np.ndarray:
        self.guard.validate_requested(
            [split], operation="window subset", mode=AccessMode.TRAIN_VALIDATION
        )
        return np.flatnonzero(self.windows["split"].to_numpy(dtype=str) == split)

    def __len__(self) -> int:
        return len(self.windows)

    def get(self, index: int) -> WindowRecord:
        if int(index) in self._window_cache:
            return self._window_cache[int(index)]
        row = self.windows.iloc[int(index)]
        split = str(row["split"])
        self.guard.validate_materialized([split], self.allowed_splits, operation="window get")
        key = (str(row["ticker"]), split)
        positions = self._date_positions[key]
        try:
            start = positions[pd.Timestamp(row["start_date"])]
            end = positions[pd.Timestamp(row["end_date"])]
        except KeyError as exc:
            raise DownstreamContractError(
                f"{row['window_id']}: indexed date absent from filtered panel"
            ) from exc
        length = end - start + 1
        if length != 60:
            raise DownstreamContractError(
                f"{row['window_id']}: expected 60 sessions, materialized {length}"
            )
        base = self._group_values[key][start : end + 1].copy()
        generated_mask = np.zeros((60, 25), dtype=np.float32)
        values = np.concatenate([base, generated_mask], axis=1)
        if not np.isfinite(values).all():
            raise DownstreamContractError(f"{row['window_id']}: non-finite model input")
        record = WindowRecord(
            values=values,
            label_volatility=float(row["future_realized_volatility_20d"]),
            label_return=float(row["future_total_return_20d"]),
            ticker=str(row["ticker"]),
            sector=self._group_sectors[key],
            split=split,
            window_id=str(row["window_id"]),
            decision_timestamp=pd.Timestamp(row["decision_timestamp"]),
        )
        self._window_cache[int(index)] = record
        return record


def load_downstream_store(
    panel_path: Path,
    windows_path: Path,
    transform_state_path: Path,
    *,
    allowed_splits: Sequence[str] = ("train", "validation"),
    guard: SplitAccessGuard | None = None,
    sentinel: Callable[[str], None] | None = None,
) -> DownstreamWindowStore:
    guard = guard or SplitAccessGuard()
    schema = build_feature_schema(transform_state_path)
    panel_columns = [
        "ticker",
        "decision_date",
        "decision_timestamp",
        "split",
        "sector",
        *schema.feature_names[:131],
    ]
    window_columns = [
        "window_id",
        "ticker",
        "split",
        "start_date",
        "end_date",
        "decision_timestamp",
        "target_is_valid",
        "future_realized_volatility_20d",
        "future_total_return_20d",
    ]
    panel = read_filtered_parquet(
        panel_path,
        allowed_splits=allowed_splits,
        columns=panel_columns,
        guard=guard,
        sentinel=sentinel,
    )
    windows = read_filtered_parquet(
        windows_path,
        allowed_splits=allowed_splits,
        columns=window_columns,
        guard=guard,
        sentinel=sentinel,
    )
    assert isinstance(panel, pd.DataFrame)
    assert isinstance(windows, pd.DataFrame)
    return DownstreamWindowStore(panel, windows, schema, guard=guard, allowed_splits=allowed_splits)
