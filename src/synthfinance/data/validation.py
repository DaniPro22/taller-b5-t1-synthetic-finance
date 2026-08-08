"""Tabular contract validation and reusable leakage gates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd
from pydantic import BaseModel, ValidationError

from synthfinance.data.pit import PITJoinError, assert_no_pit_leakage
from synthfinance.data.schemas import (
    FundamentalObservationPIT,
    MacroDailyStatePIT,
    MacroObservationPIT,
    SyntheticDailySample,
)


class DataContractError(ValueError):
    """Raised when a canonical table violates its declared contract."""


@dataclass(frozen=True)
class TableContract:
    """Row model and cross-row invariants for one canonical table."""

    row_model: type[BaseModel]
    logical_key: tuple[str, ...]
    utc_columns: tuple[str, ...]
    chronological_columns: tuple[str, ...]
    dtype_kinds: tuple[tuple[str, str], ...]


TABLE_CONTRACTS: dict[str, TableContract] = {
    "macro_observations_pit": TableContract(
        MacroObservationPIT,
        ("series_id", "reference_end", "vintage_at_ts", "release_at_ts"),
        ("release_at_ts", "available_at_ts", "vintage_at_ts"),
        ("series_id", "available_at_ts"),
        (("value", "float64"), ("is_revision", "bool")),
    ),
    "macro_daily_state_pit": TableContract(
        MacroDailyStatePIT,
        ("date", "series_id"),
        ("last_release_at_ts",),
        ("series_id", "date"),
        (
            ("last_known_value", "float64"),
            ("official_value", "float64"),
            ("observed_mask", "int8"),
            ("is_release_day", "bool"),
            ("is_official_observation", "bool"),
        ),
    ),
    "synthetic_daily_samples": TableContract(
        SyntheticDailySample,
        ("run_id", "sample_id", "series_id", "date"),
        ("max_available_at_used",),
        ("run_id", "sample_id", "series_id", "date"),
        (
            ("synthetic_value_raw", "float64"),
            ("synthetic_value_projected", "float64"),
            ("constraint_violation_raw", "float64"),
            ("constraint_violation_final", "float64"),
            ("seed", "integer"),
            ("sample_id", "integer"),
            ("is_synthetic", "bool"),
        ),
    ),
    "fundamental_observations_pit": TableContract(
        FundamentalObservationPIT,
        (
            "ticker",
            "cik",
            "feature_id",
            "period_end",
            "available_at_ts",
            "accession_number",
        ),
        ("available_at_ts",),
        ("ticker", "feature_id", "available_at_ts"),
        (
            ("value", "float64"),
            ("is_reliable", "bool"),
            ("is_restatement", "bool"),
        ),
    ),
}


def _validate_utc_column(frame: pd.DataFrame, column: str) -> list[str]:
    if column not in frame.columns:
        return []
    non_null = frame[column].dropna()
    if non_null.empty:
        return []
    if not isinstance(frame[column].dtype, pd.DatetimeTZDtype):
        return [f"{column} must have dtype datetime64[ns, UTC]"]
    if str(frame[column].dt.tz) != "UTC":
        return [f"{column} must use UTC timezone"]
    return []


def _records_for_model(frame: pd.DataFrame, model: type[BaseModel]) -> list[dict[str, Any]]:
    columns = list(model.model_fields)
    records = frame.loc[:, columns].to_dict(orient="records")
    return [
        {
            key: None
            if value is not None and not isinstance(value, (str, bytes)) and pd.isna(value)
            else value
            for key, value in record.items()
        }
        for record in records
    ]


def _validate_dtype_kind(frame: pd.DataFrame, column: str, kind: str) -> list[str]:
    non_null = frame[column].dropna()
    if non_null.empty:
        return []
    dtype = frame[column].dtype
    checks = {
        "bool": pd.api.types.is_bool_dtype(dtype),
        "float64": pd.api.types.is_float_dtype(dtype) and getattr(dtype, "itemsize", 0) == 8,
        "int8": pd.api.types.is_integer_dtype(dtype) and getattr(dtype, "itemsize", 0) == 1,
        "integer": pd.api.types.is_integer_dtype(dtype),
    }
    if kind not in checks:
        raise DataContractError(f"unsupported dtype kind in contract: {kind}")
    if checks[kind]:
        return []
    return [f"{column} must have canonical dtype {kind}; got {dtype}"]


def validate_table(
    frame: pd.DataFrame,
    contract_name: str,
    *,
    max_row_errors: int = 10,
) -> None:
    """Validate required columns, row schemas, keys, UTC and chronological order."""

    try:
        contract = TABLE_CONTRACTS[contract_name]
    except KeyError as exc:
        raise DataContractError(f"unknown table contract: {contract_name}") from exc

    required = set(contract.row_model.model_fields)
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise DataContractError(f"{contract_name} missing required columns: {missing}")

    errors: list[str] = []
    for column in contract.utc_columns:
        errors.extend(_validate_utc_column(frame, column))
    for column, kind in contract.dtype_kinds:
        errors.extend(_validate_dtype_kind(frame, column, kind))

    duplicates = frame.duplicated(list(contract.logical_key), keep=False)
    if duplicates.any():
        errors.append(
            f"logical key {list(contract.logical_key)} has {int(duplicates.sum())} duplicate rows"
        )

    chronological = frame.sort_values(list(contract.chronological_columns), kind="stable")
    if not frame.index.equals(chronological.index):
        errors.append(
            f"rows must be ordered by chronological columns {list(contract.chronological_columns)}"
        )

    row_errors = 0
    for row_number, record in enumerate(_records_for_model(frame, contract.row_model)):
        try:
            contract.row_model.model_validate(record)
        except ValidationError as exc:
            errors.append(f"row {row_number}: {exc.errors(include_url=False)}")
            row_errors += 1
            if row_errors >= max_row_errors:
                errors.append(f"row validation stopped after {max_row_errors} errors")
                break

    if errors:
        raise DataContractError(f"{contract_name} validation failed: " + "; ".join(errors))


def validate_causal_lineage(
    frame: pd.DataFrame,
    *,
    max_available_col: str = "max_available_at_used",
    prediction_time_col: str = "prediction_timestamp",
) -> None:
    """Apply the common PIT invariant to generated causal lineage."""

    try:
        assert_no_pit_leakage(
            frame,
            available_time_col=max_available_col,
            decision_time_col=prediction_time_col,
        )
    except PITJoinError as exc:
        raise DataContractError(f"causal lineage validation failed: {exc}") from exc
