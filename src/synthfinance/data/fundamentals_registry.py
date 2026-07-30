"""Frozen registry contract for the 6/6 filing-event fundamentals pilot."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from synthfinance.settings import PROJECT_ROOT

DEFAULT_FUNDAMENTALS_REGISTRY_PATH = (
    PROJECT_ROOT / "configs" / "data" / "fundamentals_pilot.yaml"
)

APPROVED_COMPANIES = {
    ("CVX", "0000093410", "Energy"),
    ("DVN", "0001090012", "Energy"),
    ("OXY", "0000797468", "Energy"),
    ("CTRA", "0000858470", "Energy"),
    ("OKE", "0001039684", "Energy"),
    ("HAL", "0000045012", "Energy"),
    ("CNP", "0001130310", "Utilities"),
    ("D", "0000715957", "Utilities"),
    ("PEG", "0000788784", "Utilities"),
    ("AEE", "0001002910", "Utilities"),
    ("EIX", "0000827052", "Utilities"),
    ("AEP", "0000004904", "Utilities"),
}

APPROVED_FEATURE_COLUMNS = (
    "quarterly_assets_usd",
    "quarterly_equity_usd",
    "quarterly_cash_and_cash_equivalents_usd",
    "quarterly_long_term_debt_usd",
    "quarterly_current_assets_usd",
    "quarterly_current_liabilities_usd",
    "quarterly_revenue_usd",
    "quarterly_net_income_usd",
    "quarterly_operating_cash_flow_usd",
    "quarterly_capital_expenditure_usd",
)


class FundamentalsRegistryError(ValueError):
    """Raised when the frozen fundamentals registry violates its contract."""


class FundamentalsSourceSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_name: str
    source_config: str
    root_env: str
    scope_env: str
    pit_scope_env: str
    required_assets: tuple[str, ...]
    interface_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    feature_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    access_mode: Literal["read_only"]


class ReliabilityPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    method: Literal["certified_interface_and_normalization_flags"]
    reliable_when_present_and_flags_exclude: tuple[str, ...]
    missing_is_reliable: Literal[False]


class RestatementPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    preserve_all_versions: Literal[True]
    logical_key: tuple[str, ...]
    initial_publication: Literal["earliest_available_version"]
    amendment: Literal["form_suffix_or_normalization_flag"]
    restatement: Literal["later_version_with_changed_value"]
    deduplicate_by_period_end: Literal[False]


class MissingPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    imputation: Literal["none"]
    winsorization: Literal["none"]
    forward_fill: Literal[False]
    interpolation: Literal[False]
    representation: Literal["absent_native_observation_plus_quality_gap"]
    long_term_debt_requires_mask: Literal[True]


class CompanySpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ticker: str = Field(min_length=1)
    cik: str = Field(pattern=r"^\d{10}$")
    sector: Literal["Energy", "Utilities"]
    enabled: Literal[True]


class FeatureSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    feature_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    source_column: str = Field(pattern=r"^quarterly_[a-z0-9_]+_usd$")
    lineage_feature_name: str = Field(pattern=r"^[a-z0-9_]+_usd$")
    feature_type: Literal["stock", "flow"]
    unit: Literal["USD"]
    period_semantics: Literal[
        "instant_at_quarter_end",
        "normalized_discrete_quarter",
    ]
    sign_policy: str

    @model_validator(mode="after")
    def semantics_match_type(self) -> FeatureSpec:
        expected = (
            "instant_at_quarter_end"
            if self.feature_type == "stock"
            else "normalized_discrete_quarter"
        )
        if self.period_semantics != expected:
            raise ValueError("feature_type and period_semantics are inconsistent")
        return self


class DocumentaryCompany(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ticker: str
    cik: str = Field(pattern=r"^\d{10}$")
    sector: Literal["Energy", "Utilities"]
    enabled: Literal[False]
    reason: str


class DocumentaryFeature(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    feature_id: str
    enabled: Literal[False]
    reason: str


class DocumentarySubstitutes(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    companies: tuple[DocumentaryCompany, ...]
    features: tuple[DocumentaryFeature, ...]


class FundamentalsRegistry(BaseModel):
    """Immutable, human-approved registry for native fundamentals export."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    registry_version: str
    status: Literal["frozen"]
    description: str
    period_start: date
    period_end: date
    source: FundamentalsSourceSpec
    reliability_policy: ReliabilityPolicy
    restatement_policy: RestatementPolicy
    missing_policy: MissingPolicy
    companies: tuple[CompanySpec, ...]
    features: tuple[FeatureSpec, ...]
    documentary_substitutes: DocumentarySubstitutes

    @model_validator(mode="after")
    def frozen_selection_is_exact(self) -> FundamentalsRegistry:
        if (self.period_start, self.period_end) != (date(2010, 1, 1), date(2026, 1, 23)):
            raise ValueError("fundamentals pilot cutoff must be 2010-01-01 through 2026-01-23")
        identities = {(item.ticker, item.cik, item.sector) for item in self.companies}
        if len(self.companies) != 12 or identities != APPROVED_COMPANIES:
            raise ValueError("fundamentals pilot must contain the exact 12 approved identities")
        counts = Counter(item.sector for item in self.companies)
        if counts != {"Energy": 6, "Utilities": 6}:
            raise ValueError(f"fundamentals pilot sector counts must be 6/6; got {dict(counts)}")
        columns = tuple(item.source_column for item in self.features)
        if len(self.features) != 10 or columns != APPROVED_FEATURE_COLUMNS:
            raise ValueError("fundamentals pilot must contain the exact ten approved columns")
        ids = [item.feature_id for item in self.features]
        if len(ids) != len(set(ids)):
            raise ValueError("fundamentals feature_id values must be unique")
        if {"liabilities", "free_cash_flow"} & set(ids):
            raise ValueError("liabilities and free_cash_flow cannot be source features")
        expected_key = (
            "ticker",
            "cik",
            "feature_id",
            "period_end",
            "available_at_ts",
            "accession_number",
        )
        if self.restatement_policy.logical_key != expected_key:
            raise ValueError("restatement logical key differs from the approved contract")
        return self

    def company_map(self) -> dict[tuple[str, str], CompanySpec]:
        return {(item.ticker, item.cik): item for item in self.companies}

    def feature_map(self) -> dict[str, FeatureSpec]:
        return {item.feature_id: item for item in self.features}


def load_fundamentals_registry(
    path: Path = DEFAULT_FUNDAMENTALS_REGISTRY_PATH,
) -> FundamentalsRegistry:
    """Load and validate the frozen registry without opening SEC data."""

    if not path.is_file():
        raise FundamentalsRegistryError(f"fundamentals registry does not exist: {path}")
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise FundamentalsRegistryError(f"cannot read fundamentals registry {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise FundamentalsRegistryError("fundamentals registry root must be a mapping")
    return FundamentalsRegistry.model_validate(payload)


def fundamentals_registry_hash(registry: FundamentalsRegistry) -> str:
    """Hash the normalized registry deterministically."""

    canonical = json.dumps(
        registry.model_dump(mode="json"),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
