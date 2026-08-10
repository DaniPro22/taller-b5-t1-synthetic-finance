"""Frozen market universe, source and target configuration contracts."""

from __future__ import annotations

import json
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from synthfinance.settings import PROJECT_ROOT

DEFAULT_MARKET_UNIVERSE_PATH = PROJECT_ROOT / "configs" / "data" / "market_universe.yaml"
DEFAULT_MARKET_SOURCE_PATH = PROJECT_ROOT / "configs" / "data_sources" / "market_prices.yaml"
DEFAULT_MARKET_TARGET_PATH = PROJECT_ROOT / "configs" / "targets" / "market_targets_20d.yaml"


class MarketRegistryError(ValueError):
    """Raised when a frozen market contract is missing or inconsistent."""


class AliasPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    documentary_alias: str
    alias_valid_to: date
    download_enabled_for_alias: bool = False
    rationale: str


class MarketSymbol(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    canonical_ticker: str
    source_symbol: str
    cik: str | None
    sector: Literal["Energy", "Utilities", "Global"]
    role: Literal["target", "benchmark"]
    exchange: Literal["NYSE", "NASDAQ"]
    calendar: Literal["XNYS", "XNAS"]
    coverage_start: date
    coverage_end: date
    enabled: bool = True
    alias_policy: AliasPolicy | None = None

    @model_validator(mode="after")
    def identity_contract(self) -> MarketSymbol:
        if self.role == "target" and (self.cik is None or len(self.cik) != 10):
            raise ValueError("target symbols require a ten-character CIK")
        if self.role == "benchmark" and self.cik is not None:
            raise ValueError("benchmarks must not carry a corporate CIK")
        if self.canonical_ticker == "CTRA":
            if self.source_symbol != "CTRA" or self.alias_policy is None:
                raise ValueError("CTRA must use its approved documentary alias policy")
            if self.alias_policy.download_enabled_for_alias:
                raise ValueError("the current COG symbol must never be downloaded")
        return self


class MarketUniverse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    registry_version: str
    status: Literal["frozen"]
    period_start: date
    period_end: date
    provider: Literal["tiingo_eod"]
    common_calendar: Literal["US_EQUITY_XNYS_XNAS"]
    symbols: tuple[MarketSymbol, ...]
    source_lineage: dict[str, object]

    @model_validator(mode="after")
    def exact_universe(self) -> MarketUniverse:
        enabled = tuple(item for item in self.symbols if item.enabled)
        expected_targets = {
            "CVX",
            "DVN",
            "OXY",
            "CTRA",
            "OKE",
            "HAL",
            "CNP",
            "D",
            "PEG",
            "AEE",
            "EIX",
            "AEP",
        }
        expected_benchmarks = {"XLE", "XLU", "SPY"}
        targets = {item.canonical_ticker for item in enabled if item.role == "target"}
        benchmarks = {item.canonical_ticker for item in enabled if item.role == "benchmark"}
        if targets != expected_targets or benchmarks != expected_benchmarks or len(enabled) != 15:
            raise ValueError(
                "market universe must contain the approved 12 targets and 3 benchmarks"
            )
        if len({item.source_symbol for item in enabled}) != 15:
            raise ValueError("source symbols must be unique")
        if self.period_start != date(2010, 1, 1) or self.period_end != date(2026, 1, 23):
            raise ValueError("market period differs from the approved cutoff")
        return self

    @property
    def enabled_symbols(self) -> tuple[MarketSymbol, ...]:
        return tuple(item for item in self.symbols if item.enabled)

    @property
    def target_symbols(self) -> tuple[MarketSymbol, ...]:
        return tuple(item for item in self.enabled_symbols if item.role == "target")


class MarketSourceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source_id: Literal["tiingo_eod"]
    base_url: str
    api_key_env: Literal["TIINGO_API_KEY"]
    authentication: Literal["authorization_header"]
    timeout_seconds: int = Field(gt=0)
    max_retries: int = Field(ge=0)
    retry_backoff_seconds: float = Field(ge=0)
    format: Literal["json"]
    resample_frequency: Literal["daily"]
    required_price_fields: tuple[str, ...]
    persist_raw_responses: Literal[False]
    redact_query_parameters: tuple[str, ...]


class MarketTargetConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    contract_version: str
    status: Literal["frozen"]
    price_field: Literal["adjClose"]
    returns: Literal["logarithmic"]
    horizon_sessions: Literal[20]
    annualization_sessions: Literal[252]
    center_returns: Literal[False]
    decision_calendar: Literal["US_EQUITY_XNYS_XNAS"]
    decision_delay_seconds_after_close: int = Field(gt=0)
    primary_target: Literal["future_realized_volatility_20d"]
    secondary_target: Literal["future_total_return_20d"]
    target_roles: tuple[Literal["target"], ...]
    invalid_when: tuple[str, ...]
    missing_policy: dict[str, bool]
    dividend_policy: dict[str, bool]
    split_policy: dict[str, bool]


def _load(path: Path, model: type[BaseModel]) -> BaseModel:
    if not path.is_file():
        raise MarketRegistryError(f"market configuration does not exist: {path}")
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        return model.model_validate(payload)
    except (OSError, UnicodeError, yaml.YAMLError, ValueError) as exc:
        raise MarketRegistryError(f"invalid market configuration {path}: {exc}") from exc


def load_market_universe(path: Path = DEFAULT_MARKET_UNIVERSE_PATH) -> MarketUniverse:
    return MarketUniverse.model_validate(_load(path, MarketUniverse))


def load_market_source(path: Path = DEFAULT_MARKET_SOURCE_PATH) -> MarketSourceConfig:
    return MarketSourceConfig.model_validate(_load(path, MarketSourceConfig))


def load_market_targets(path: Path = DEFAULT_MARKET_TARGET_PATH) -> MarketTargetConfig:
    return MarketTargetConfig.model_validate(_load(path, MarketTargetConfig))


def config_hash(model: BaseModel) -> str:
    payload = json.dumps(model.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode()).hexdigest()
