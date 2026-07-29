"""Frozen chronological splits and NYSE-session embargo policy."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from itertools import pairwise
from pathlib import Path
from typing import Literal

import pandas as pd
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from synthfinance.settings import PROJECT_ROOT

DEFAULT_SPLIT_CONFIG_PATH = PROJECT_ROOT / "configs" / "splits" / "default.yaml"
AssignedSplit = Literal["train", "validation", "test", "embargo", "out_of_scope"]


class SplitConfigError(ValueError):
    """Raised when split configuration or assignment is invalid."""


class ChronologicalSplitConfig(BaseModel):
    """Immutable dates and embargo shared by every experiment."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    train_start: date
    train_end: date
    validation_start: date
    validation_end: date
    test_start: date
    test_end: date
    embargo_sessions: int = Field(ge=0)

    @model_validator(mode="after")
    def partitions_are_ordered(self) -> ChronologicalSplitConfig:
        boundaries = (
            self.train_start,
            self.train_end,
            self.validation_start,
            self.validation_end,
            self.test_start,
            self.test_end,
        )
        if any(left >= right for left, right in pairwise(boundaries)):
            raise ValueError(
                "split dates must satisfy train_start < train_end < validation_start "
                "< validation_end < test_start < test_end"
            )
        return self


def load_split_config(path: Path = DEFAULT_SPLIT_CONFIG_PATH) -> ChronologicalSplitConfig:
    """Load and strictly validate a chronological split YAML."""

    if not path.is_file():
        raise SplitConfigError(f"split configuration does not exist: {path}")
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise SplitConfigError(f"cannot read split configuration {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise SplitConfigError(f"split configuration root must be a mapping: {path}")
    return ChronologicalSplitConfig.model_validate(payload)


def split_for_date(value: date, config: ChronologicalSplitConfig) -> AssignedSplit:
    """Assign one date without applying an embargo."""

    if config.train_start <= value <= config.train_end:
        return "train"
    if config.validation_start <= value <= config.validation_end:
        return "validation"
    if config.test_start <= value <= config.test_end:
        return "test"
    return "out_of_scope"


def embargo_session_dates(
    sessions: Iterable[date],
    config: ChronologicalSplitConfig,
) -> frozenset[date]:
    """Select the first N NYSE sessions of validation and test."""

    ordered = tuple(sorted(set(sessions)))
    embargoed: set[date] = set()
    for start, end in (
        (config.validation_start, config.validation_end),
        (config.test_start, config.test_end),
    ):
        partition_sessions = [session for session in ordered if start <= session <= end]
        if len(partition_sessions) < config.embargo_sessions:
            raise SplitConfigError(
                f"partition {start} to {end} has only {len(partition_sessions)} sessions; "
                f"cannot apply embargo_sessions={config.embargo_sessions}"
            )
        embargoed.update(partition_sessions[: config.embargo_sessions])
    return frozenset(embargoed)


def assign_splits(
    frame: pd.DataFrame,
    *,
    date_col: str,
    config: ChronologicalSplitConfig,
    market_sessions: Iterable[date] | None = None,
    output_col: str = "split",
) -> pd.DataFrame:
    """Assign chronological splits and optionally mark NYSE embargo sessions."""

    if date_col not in frame.columns:
        raise SplitConfigError(f"missing split date column: {date_col}")
    result = frame.copy()
    try:
        dates = pd.to_datetime(result[date_col], errors="raise").dt.date
    except (TypeError, ValueError) as exc:
        raise SplitConfigError(f"{date_col} must contain valid dates") from exc

    result[output_col] = [split_for_date(value, config) for value in dates]
    if market_sessions is not None and config.embargo_sessions:
        embargoed = embargo_session_dates(market_sessions, config)
        result.loc[dates.isin(embargoed), output_col] = "embargo"
    return result


def assert_split_order(
    frame: pd.DataFrame,
    *,
    date_col: str,
    split_col: str = "split",
) -> None:
    """Reject random/interleaved chronological partitions."""

    if date_col not in frame.columns or split_col not in frame.columns:
        raise SplitConfigError(f"required columns are {date_col!r} and {split_col!r}")
    rank = {"train": 0, "embargo": 1, "validation": 2, "test": 3, "out_of_scope": -1}
    scoped = frame.loc[frame[split_col] != "out_of_scope", [date_col, split_col]].copy()
    scoped = scoped.sort_values(date_col, kind="stable")
    try:
        ranks = scoped[split_col].map(rank)
    except TypeError as exc:
        raise SplitConfigError("split labels must be scalar strings") from exc
    if ranks.isna().any():
        unknown = sorted(set(scoped.loc[ranks.isna(), split_col].astype(str)))
        raise SplitConfigError(f"unknown split labels: {unknown}")

    non_embargo = scoped.loc[scoped[split_col] != "embargo", split_col].map(rank)
    if (non_embargo.diff().dropna() < 0).any():
        raise SplitConfigError("splits are interleaved or not chronologically ordered")
