"""Normalize source vintages into canonical point-in-time macro tables."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any

import pandas as pd

from synthfinance.data.macro_ingest import RawMacroBatch
from synthfinance.data.pit import conservative_date_available_at, pit_asof_join
from synthfinance.data.registry import MacroFeatureSpec, MacroRegistry, SourceKind
from synthfinance.data.schemas import NativeFrequency
from synthfinance.data.splits import ChronologicalSplitConfig, split_for_date
from synthfinance.data.validation import DataContractError, validate_table


class MacroNormalizationError(ValueError):
    """Raised when raw source records cannot prove the canonical PIT contract."""


@dataclass(frozen=True)
class SeriesNormalizationReport:
    """Auditable normalization counts for one registry series."""

    series_id: str
    raw_records: int
    normalized_records: int
    missing_value_records: int
    initial_releases: int
    revisions: int
    raw_hash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NormalizedMacroData:
    """Canonical observations and their per-series normalization evidence."""

    observations: pd.DataFrame
    reports: tuple[SeriesNormalizationReport, ...]


MACRO_OBSERVATION_COLUMNS = (
    "series_id",
    "source",
    "source_dataset",
    "geo",
    "sector_scope",
    "native_frequency",
    "variable_type",
    "reference_start",
    "reference_end",
    "release_at_ts",
    "available_at_ts",
    "vintage_at_ts",
    "value",
    "unit",
    "seasonal_adjustment",
    "is_revision",
    "revision_number",
    "availability_precision",
    "quality_flag",
    "source_url_or_id",
    "raw_hash",
    "run_id",
    "observation_date",
    "vintage_date",
    "is_initial_release",
    "previous_value",
    "request_lineage_json",
)

MACRO_DAILY_STATE_COLUMNS = (
    "date",
    "series_id",
    "last_known_value",
    "last_release_at_ts",
    "days_since_release",
    "is_release_day",
    "is_official_observation",
    "official_value",
    "observed_mask",
    "native_frequency",
    "variable_type",
    "transform_id",
    "split",
)


def _parse_source_date(value: object, *, field_name: str, series_id: str) -> date:
    if not isinstance(value, str):
        raise MacroNormalizationError(
            f"{series_id}: {field_name} must be an ISO date string; got {value!r}"
        )
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise MacroNormalizationError(f"{series_id}: invalid {field_name}={value!r}") from exc


def _parse_reference_period(
    value: object,
    *,
    frequency: NativeFrequency,
    series_id: str,
) -> date:
    if not isinstance(value, str):
        raise MacroNormalizationError(
            f"{series_id}: reference period must be a string; got {value!r}"
        )
    if frequency is NativeFrequency.MONTHLY and len(value) == 7:
        value = f"{value}-01"
    elif frequency is NativeFrequency.QUARTERLY and len(value) == 7 and value[4:6] == "-Q":
        try:
            quarter = int(value[-1])
            return date(int(value[:4]), (quarter - 1) * 3 + 1, 1)
        except (ValueError, TypeError) as exc:
            raise MacroNormalizationError(
                f"{series_id}: invalid quarterly period={value!r}"
            ) from exc
    return _parse_source_date(value, field_name="reference_period", series_id=series_id)


def _reference_interval(reference_date: date, frequency: NativeFrequency) -> tuple[date, date]:
    if frequency is NativeFrequency.WEEKLY:
        return reference_date - timedelta(days=6), reference_date
    timestamp = pd.Timestamp(reference_date)
    if frequency is NativeFrequency.MONTHLY:
        start = timestamp.to_period("M").start_time.date()
        end = timestamp.to_period("M").end_time.date()
        return start, end
    if frequency is NativeFrequency.QUARTERLY:
        start = timestamp.to_period("Q").start_time.date()
        end = timestamp.to_period("Q").end_time.date()
        return start, end
    raise MacroNormalizationError(f"unsupported low-frequency registry value: {frequency.value}")


def normalize_alfred_batch(
    batch: RawMacroBatch,
    spec: MacroFeatureSpec,
    *,
    run_id: str,
) -> tuple[pd.DataFrame, SeriesNormalizationReport]:
    """Normalize ALFRED release events using original vintage date as availability."""

    if spec.source is not SourceKind.FRED_ALFRED or batch.series_id != spec.series_id:
        raise MacroNormalizationError(f"batch/source mismatch for {spec.series_id}")

    normalized: list[dict[str, Any]] = []
    missing_values = int(batch.request_metadata.get("snapshot_missing_values", 0))
    for raw in batch.records:
        raw_value = raw.get("value")
        if raw_value in {None, "", "."}:
            missing_values += 1
            continue
        try:
            value = float(raw_value)
        except (TypeError, ValueError) as exc:
            raise MacroNormalizationError(
                f"{spec.series_id}: non-numeric observation value {raw_value!r}"
            ) from exc
        reference_date = _parse_source_date(
            raw.get("date"),
            field_name="date",
            series_id=spec.series_id,
        )
        vintage_date = _parse_source_date(
            raw.get("vintage_date", raw.get("realtime_start")),
            field_name="vintage_date",
            series_id=spec.series_id,
        )
        reference_start, reference_end = _reference_interval(
            reference_date,
            spec.native_frequency,
        )
        availability = conservative_date_available_at(vintage_date)
        previous_raw = raw.get("previous_value")
        try:
            previous_value = None if previous_raw in {None, "", "."} else float(previous_raw)
        except (TypeError, ValueError) as exc:
            raise MacroNormalizationError(
                f"{spec.series_id}: non-numeric previous value {previous_raw!r}"
            ) from exc
        is_initial = raw.get("is_initial_release")
        is_revision = raw.get("is_revision")
        lineage = {
            "adapter": batch.request_metadata.get("adapter", "offline_fixture"),
            "source_code": batch.source_code,
            "vintage_date": vintage_date.isoformat(),
            "raw_hash": batch.raw_hash,
            "vintage_count": batch.request_metadata.get("vintage_count"),
            "vintage_batches": batch.request_metadata.get("vintage_batches"),
        }
        normalized.append(
            {
                "series_id": spec.series_id,
                "source": "FRED_ALFRED",
                "source_dataset": batch.source_dataset,
                "geo": "US",
                "sector_scope": spec.sector_scope,
                "native_frequency": spec.native_frequency.value,
                "variable_type": spec.variable_type.value,
                "reference_start": reference_start,
                "reference_end": reference_end,
                "release_at_ts": availability,
                "available_at_ts": availability,
                "vintage_at_ts": availability,
                "value": value,
                "unit": spec.unit,
                "seasonal_adjustment": spec.seasonal_adjustment,
                "availability_precision": "date_only",
                "quality_flag": "valid",
                "source_url_or_id": f"{spec.source_url}#{batch.source_code}",
                "raw_hash": batch.raw_hash,
                "run_id": run_id,
                "observation_date": reference_date,
                "vintage_date": vintage_date,
                "is_initial_release": is_initial,
                "is_revision": is_revision,
                "previous_value": previous_value,
                "request_lineage_json": json.dumps(
                    lineage,
                    ensure_ascii=True,
                    separators=(",", ":"),
                    sort_keys=True,
                ),
            }
        )

    frame = pd.DataFrame(normalized)
    if frame.empty:
        raise MacroNormalizationError(
            f"{spec.series_id}: no numeric observations remain after normalization"
        )
    frame = frame.sort_values(
        ["series_id", "available_at_ts", "reference_end"],
        kind="stable",
    ).reset_index(drop=True)
    event_order = frame.groupby(["series_id", "reference_end"], sort=False).cumcount()
    missing_initial_flags = frame["is_initial_release"].isna()
    frame.loc[missing_initial_flags, "is_initial_release"] = event_order.eq(0)
    missing_revision_flags = frame["is_revision"].isna()
    frame.loc[missing_revision_flags, "is_revision"] = event_order.gt(0)
    frame["is_initial_release"] = frame["is_initial_release"].astype(bool)
    frame["is_revision"] = frame["is_revision"].astype(bool)
    inconsistent = frame["is_initial_release"] == frame["is_revision"]
    if inconsistent.any():
        raise MacroNormalizationError(f"{spec.series_id}: initial/revision flags are inconsistent")
    frame["revision_number"] = (
        frame.groupby(["series_id", "reference_end"], sort=False)["is_revision"]
        .cumsum()
        .astype("int64")
    )
    frame["value"] = frame["value"].astype("float64")
    derived_previous = frame.groupby(
        ["series_id", "reference_end"],
        sort=False,
    )["value"].shift(1)
    needs_previous = frame["is_revision"] & frame["previous_value"].isna()
    frame.loc[needs_previous, "previous_value"] = derived_previous.loc[needs_previous]
    frame["previous_value"] = frame["previous_value"].astype("float64")
    frame = frame.loc[:, MACRO_OBSERVATION_COLUMNS]
    try:
        validate_table(frame, "macro_observations_pit")
    except DataContractError as exc:
        raise MacroNormalizationError(str(exc)) from exc

    report = SeriesNormalizationReport(
        series_id=spec.series_id,
        raw_records=len(batch.records),
        normalized_records=len(frame),
        missing_value_records=missing_values,
        initial_releases=int((~frame["is_revision"]).sum()),
        revisions=int(frame["is_revision"].sum()),
        raw_hash=batch.raw_hash,
    )
    return frame, report


def normalize_latest_batch(
    batch: RawMacroBatch,
    spec: MacroFeatureSpec,
    *,
    run_id: str,
) -> tuple[pd.DataFrame, SeriesNormalizationReport]:
    """Normalize a latest-vintage snapshot with an approved conservative release lag."""

    if batch.series_id != spec.series_id:
        raise MacroNormalizationError(f"batch/source mismatch for {spec.series_id}")
    if spec.vintage_policy != "release_aware_latest_vintage":
        raise MacroNormalizationError(
            f"{spec.series_id}: unsupported vintage_policy={spec.vintage_policy}"
        )
    if spec.release_lag_policy != "fixed_calendar_days_after_reference_end":
        raise MacroNormalizationError(
            f"{spec.series_id}: unsupported release_lag_policy={spec.release_lag_policy}"
        )

    value_field = spec.source_data_field if spec.source is SourceKind.EIA else "value"
    period_field = "period" if spec.source is SourceKind.EIA else "date"
    normalized: list[dict[str, Any]] = []
    missing_values = 0
    for raw in batch.records:
        raw_value = raw.get(value_field)
        if raw_value in {None, "", "."}:
            missing_values += 1
            continue
        try:
            value = float(raw_value)
        except (TypeError, ValueError) as exc:
            raise MacroNormalizationError(
                f"{spec.series_id}: non-numeric observation value {raw_value!r}"
            ) from exc
        reference_date = _parse_reference_period(
            raw.get(period_field),
            frequency=spec.native_frequency,
            series_id=spec.series_id,
        )
        reference_start, reference_end = _reference_interval(
            reference_date,
            spec.native_frequency,
        )
        inferred_release_date = reference_end + timedelta(days=spec.release_lag_days)
        availability = conservative_date_available_at(inferred_release_date)
        lineage = {
            "adapter": batch.request_metadata.get("adapter", "offline_fixture"),
            "source_code": batch.source_code,
            "source_endpoint": spec.source_endpoint,
            "source_data_field": value_field,
            "source_facets": dict(sorted(spec.source_facets.items())),
            "raw_hash": batch.raw_hash,
            "vintage_policy": spec.vintage_policy,
            "availability_method": spec.release_lag_policy,
            "release_lag_days": spec.release_lag_days,
        }
        normalized.append(
            {
                "series_id": spec.series_id,
                "source": "EIA" if spec.source is SourceKind.EIA else "FRED",
                "source_dataset": batch.source_dataset,
                "geo": "US",
                "sector_scope": spec.sector_scope,
                "native_frequency": spec.native_frequency.value,
                "variable_type": spec.variable_type.value,
                "reference_start": reference_start,
                "reference_end": reference_end,
                "release_at_ts": availability,
                "available_at_ts": availability,
                "vintage_at_ts": pd.NaT,
                "value": value,
                "unit": spec.unit,
                "seasonal_adjustment": spec.seasonal_adjustment,
                "availability_precision": spec.availability_precision,
                "quality_flag": "valid_latest_vintage_inferred_release",
                "source_url_or_id": f"{spec.source_url}#{batch.source_code}",
                "raw_hash": batch.raw_hash,
                "run_id": run_id,
                "observation_date": reference_date,
                "vintage_date": None,
                "is_initial_release": True,
                "is_revision": False,
                "revision_number": 0,
                "previous_value": None,
                "request_lineage_json": json.dumps(
                    lineage,
                    ensure_ascii=True,
                    separators=(",", ":"),
                    sort_keys=True,
                ),
            }
        )

    frame = pd.DataFrame(normalized)
    if frame.empty:
        raise MacroNormalizationError(
            f"{spec.series_id}: no numeric observations remain after normalization"
        )
    frame["release_at_ts"] = pd.to_datetime(frame["release_at_ts"], utc=True)
    frame["available_at_ts"] = pd.to_datetime(frame["available_at_ts"], utc=True)
    frame["vintage_at_ts"] = pd.to_datetime(frame["vintage_at_ts"], utc=True)
    frame["value"] = frame["value"].astype("float64")
    frame["previous_value"] = frame["previous_value"].astype("float64")
    frame["is_revision"] = frame["is_revision"].astype(bool)
    duplicates = frame.duplicated(["series_id", "reference_end"], keep=False)
    if duplicates.any():
        raise MacroNormalizationError(
            f"{spec.series_id}: latest-vintage snapshot contains "
            f"{int(duplicates.sum())} duplicate reference periods"
        )
    frame = frame.sort_values(
        ["series_id", "available_at_ts", "reference_end"],
        kind="stable",
    ).reset_index(drop=True)
    frame = frame.loc[:, MACRO_OBSERVATION_COLUMNS]
    try:
        validate_table(frame, "macro_observations_pit")
    except DataContractError as exc:
        raise MacroNormalizationError(str(exc)) from exc
    report = SeriesNormalizationReport(
        series_id=spec.series_id,
        raw_records=len(batch.records),
        normalized_records=len(frame),
        missing_value_records=missing_values,
        initial_releases=len(frame),
        revisions=0,
        raw_hash=batch.raw_hash,
    )
    return frame, report


def normalize_batches(
    batches: dict[str, RawMacroBatch],
    registry: MacroRegistry,
    *,
    run_id: str,
) -> NormalizedMacroData:
    """Normalize all fetched batches and reject unsupported enabled source semantics."""

    specs = registry.by_id()
    frames: list[pd.DataFrame] = []
    reports: list[SeriesNormalizationReport] = []
    for series_id in sorted(batches):
        try:
            spec = specs[series_id]
        except KeyError as exc:
            raise MacroNormalizationError(f"unknown raw batch series: {series_id}") from exc
        batch = batches[series_id]
        if spec.vintage_policy == "release_aware_latest_vintage":
            frame, report = normalize_latest_batch(batch, spec, run_id=run_id)
        elif spec.source is SourceKind.FRED_ALFRED:
            frame, report = normalize_alfred_batch(batch, spec, run_id=run_id)
        else:
            raise MacroNormalizationError(
                f"{series_id}: normalization is not implemented for source={spec.source.value}"
            )
        frames.append(frame)
        reports.append(report)

    if not frames:
        raise MacroNormalizationError("no source batches are available for normalization")
    observations = pd.concat(frames, ignore_index=True)
    observations = observations.sort_values(
        ["series_id", "available_at_ts", "reference_end"],
        kind="stable",
    ).reset_index(drop=True)
    validate_table(observations, "macro_observations_pit")
    return NormalizedMacroData(observations, tuple(reports))


def _latest_release_rows(observations: pd.DataFrame) -> pd.DataFrame:
    """Choose the latest reference period when one release updates several periods."""

    ordered = observations.sort_values(
        ["series_id", "available_at_ts", "reference_end"],
        kind="stable",
    )
    latest = ordered.drop_duplicates(
        ["series_id", "available_at_ts"],
        keep="last",
    )
    return latest.loc[
        :,
        [
            "series_id",
            "available_at_ts",
            "value",
            "native_frequency",
            "variable_type",
        ],
    ].reset_index(drop=True)


def build_macro_daily_state(
    observations: pd.DataFrame,
    registry: MacroRegistry,
    *,
    split_config: ChronologicalSplitConfig,
) -> pd.DataFrame:
    """Build one leakage-safe last-known state per series and civil calendar day."""

    validate_table(observations, "macro_observations_pit")
    specs = registry.by_id()
    state_frames: list[pd.DataFrame] = []
    calendar = tuple(
        timestamp.date()
        for timestamp in pd.date_range(
            split_config.train_start,
            split_config.test_end,
            freq="D",
        )
    )
    source = _latest_release_rows(observations)
    for series_id in sorted(observations["series_id"].unique()):
        if series_id not in specs:
            raise MacroNormalizationError(f"observation has unknown series_id={series_id}")
        spec = specs[series_id]
        decisions = pd.DataFrame(
            {
                "date": calendar,
                "series_id": series_id,
                "decision_timestamp": [conservative_date_available_at(day) for day in calendar],
            }
        )
        series_source = source.loc[source["series_id"] == series_id].copy()
        joined = pit_asof_join(
            decisions,
            series_source,
            by="series_id",
        )
        joined["last_known_value"] = joined["value"].astype("float64")
        joined["last_release_at_ts"] = joined["available_at_ts"]
        local_release_dates = joined["last_release_at_ts"].dt.tz_convert("America/New_York").dt.date
        matched = joined["last_release_at_ts"].notna()
        joined["days_since_release"] = pd.array(
            [
                (day - release_day).days if is_matched else None
                for day, release_day, is_matched in zip(
                    joined["date"],
                    local_release_dates,
                    matched,
                    strict=True,
                )
            ],
            dtype="Int64",
        )
        joined["is_release_day"] = matched & (joined["date"] == local_release_dates)
        joined["is_official_observation"] = joined["is_release_day"].astype(bool)
        joined["official_value"] = joined["last_known_value"].where(
            joined["is_official_observation"]
        )
        joined["observed_mask"] = joined["is_official_observation"].astype("int8")
        joined["native_frequency"] = spec.native_frequency.value
        joined["variable_type"] = spec.variable_type.value
        joined["transform_id"] = spec.transform
        joined["split"] = [split_for_date(day, split_config) for day in joined["date"]]
        if (joined["split"] == "out_of_scope").any():
            raise MacroNormalizationError(
                "daily-state calendar unexpectedly contains out-of-scope dates"
            )
        state_frames.append(joined.loc[:, MACRO_DAILY_STATE_COLUMNS])

    state = pd.concat(state_frames, ignore_index=True)
    state = state.sort_values(["series_id", "date"], kind="stable").reset_index(drop=True)
    state["last_known_value"] = state["last_known_value"].astype("float64")
    state["official_value"] = state["official_value"].astype("float64")
    state["is_release_day"] = state["is_release_day"].astype(bool)
    state["is_official_observation"] = state["is_official_observation"].astype(bool)
    state["observed_mask"] = state["observed_mask"].astype("int8")
    try:
        validate_table(state, "macro_daily_state_pit")
    except DataContractError as exc:
        raise MacroNormalizationError(str(exc)) from exc
    return state
