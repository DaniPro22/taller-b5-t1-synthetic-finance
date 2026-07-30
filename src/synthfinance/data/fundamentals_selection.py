"""Train-only coverage audit and non-frozen SEC fundamentals proposal helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

import pandas as pd

from synthfinance.data.fundamentals_adapter import CertifiedSecBundle, FundamentalsSourceError
from synthfinance.data.splits import ChronologicalSplitConfig

FundamentalKind = Literal["stock", "flow"]


@dataclass(frozen=True)
class FundamentalCandidate:
    """One unambiguous quarterly representation available in the interface."""

    concept_id: str
    display_name: str
    interface_column: str
    lineage_feature_name: str
    variable_type: FundamentalKind
    period_semantics: str
    unit: str
    sign_policy: str
    source_concept_family: str


CANDIDATE_MAGNITUDES: tuple[FundamentalCandidate, ...] = (
    FundamentalCandidate(
        "assets",
        "Assets",
        "quarterly_assets_usd",
        "assets_usd",
        "stock",
        "instant at quarter end",
        "USD",
        "non-negative",
        "Assets",
    ),
    FundamentalCandidate(
        "liabilities",
        "Liabilities",
        "quarterly_liabilities_usd",
        "liabilities_usd",
        "stock",
        "instant at quarter end",
        "USD",
        "non-negative",
        "Liabilities",
    ),
    FundamentalCandidate(
        "equity",
        "Equity",
        "quarterly_equity_usd",
        "equity_usd",
        "stock",
        "instant at quarter end",
        "USD",
        "signed",
        "StockholdersEquity",
    ),
    FundamentalCandidate(
        "cash",
        "Cash and cash equivalents",
        "quarterly_cash_and_cash_equivalents_usd",
        "cash_and_cash_equivalents_usd",
        "stock",
        "instant at quarter end",
        "USD",
        "non-negative",
        "CashAndCashEquivalentsAtCarryingValue",
    ),
    FundamentalCandidate(
        "long_term_debt",
        "Long-term debt",
        "quarterly_long_term_debt_usd",
        "long_term_debt_usd",
        "stock",
        "instant at quarter end",
        "USD",
        "non-negative",
        "LongTermDebtNoncurrent",
    ),
    FundamentalCandidate(
        "current_assets",
        "Current assets",
        "quarterly_current_assets_usd",
        "current_assets_usd",
        "stock",
        "instant at quarter end",
        "USD",
        "non-negative",
        "AssetsCurrent",
    ),
    FundamentalCandidate(
        "current_liabilities",
        "Current liabilities",
        "quarterly_current_liabilities_usd",
        "current_liabilities_usd",
        "stock",
        "instant at quarter end",
        "USD",
        "non-negative",
        "LiabilitiesCurrent",
    ),
    FundamentalCandidate(
        "revenue",
        "Revenue",
        "quarterly_revenue_usd",
        "revenue_usd",
        "flow",
        "normalized discrete quarter; not YTD, annual or TTM",
        "USD",
        "signed; normally non-negative",
        "Revenues",
    ),
    FundamentalCandidate(
        "net_income",
        "Net income",
        "quarterly_net_income_usd",
        "net_income_usd",
        "flow",
        "normalized discrete quarter; not YTD, annual or TTM",
        "USD",
        "signed",
        "NetIncomeLoss",
    ),
    FundamentalCandidate(
        "operating_cash_flow",
        "Operating cash flow",
        "quarterly_operating_cash_flow_usd",
        "operating_cash_flow_usd",
        "flow",
        "normalized discrete quarter; not YTD, annual or TTM",
        "USD",
        "signed",
        "NetCashProvidedByUsedInOperatingActivities",
    ),
    FundamentalCandidate(
        "capex",
        "Capital expenditure",
        "quarterly_capital_expenditure_usd",
        "capital_expenditure_usd",
        "flow",
        "normalized discrete quarter; not YTD, annual or TTM",
        "USD",
        "normally non-negative acquisition amount; preserve audited negatives",
        "PaymentsToAcquirePropertyPlantAndEquipment",
    ),
    FundamentalCandidate(
        "free_cash_flow",
        "Free cash flow",
        "quarterly_free_cash_flow_usd",
        "free_cash_flow_usd",
        "flow",
        "derived normalized discrete quarter; not YTD, annual or TTM",
        "USD",
        "signed",
        "OperatingCashFlow minus CapitalExpenditure",
    ),
    FundamentalCandidate(
        "operating_income",
        "Operating income",
        "quarterly_operating_income_usd",
        "operating_income_usd",
        "flow",
        "normalized discrete quarter; not YTD, annual or TTM",
        "USD",
        "signed",
        "OperatingIncomeLoss",
    ),
    FundamentalCandidate(
        "inventories",
        "Inventories",
        "quarterly_inventory_usd",
        "inventory_usd",
        "stock",
        "instant at quarter end",
        "USD",
        "non-negative",
        "InventoryNet",
    ),
)

CANDIDATES_BY_ID = {candidate.concept_id: candidate for candidate in CANDIDATE_MAGNITUDES}

PROPOSED_MAGNITUDE_IDS: tuple[str, ...] = (
    "assets",
    "equity",
    "cash",
    "long_term_debt",
    "current_assets",
    "current_liabilities",
    "revenue",
    "net_income",
    "operating_cash_flow",
    "capex",
)

LOGICAL_EVENT_KEY: tuple[str, ...] = (
    "ticker",
    "cik",
    "feature_id",
    "period_end",
    "available_at_ts",
    "accession_number",
)


@dataclass(frozen=True)
class FundamentalsAudit:
    """In-memory audit evidence; no dataset export or frozen selection."""

    long_events: pd.DataFrame
    feature_audit: pd.DataFrame
    company_audit: pd.DataFrame
    coverage_matrix: pd.DataFrame
    proposed_energy: tuple[tuple[str, str], ...]
    proposed_utilities: tuple[tuple[str, str], ...]


def _lineage_items(value: object) -> list[dict[str, Any]]:
    if isinstance(value, list):
        items = value
    elif isinstance(value, str):
        try:
            items = json.loads(value)
        except json.JSONDecodeError as exc:
            raise FundamentalsSourceError("invalid quarterly_feature_lineage_json") from exc
    else:
        raise FundamentalsSourceError("quarterly_feature_lineage_json must be a JSON array")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise FundamentalsSourceError("quarterly feature lineage must contain objects")
    return items


def _split_name(timestamp: pd.Timestamp, split: ChronologicalSplitConfig) -> str:
    day = timestamp.date()
    if split.train_start <= day <= split.train_end:
        return "train"
    if split.validation_start <= day <= split.validation_end:
        return "validation"
    if split.test_start <= day <= split.test_end:
        return "test"
    return "outside"


def build_candidate_event_table(
    interface: pd.DataFrame,
    split: ChronologicalSplitConfig,
) -> pd.DataFrame:
    """Explode candidate cells while preserving every filing/version event."""

    source = interface.copy(deep=True)
    source["cik"] = source["cik"].astype("string")
    source["available_at_ts"] = pd.to_datetime(source["available_at_ts"], utc=True)
    records: list[dict[str, Any]] = []
    for row in source.itertuples(index=False):
        lineage = {
            str(item.get("feature_name")): item
            for item in _lineage_items(row.quarterly_feature_lineage_json)
        }
        for candidate in CANDIDATE_MAGNITUDES:
            value = getattr(row, candidate.interface_column)
            if pd.isna(value):
                continue
            item = lineage.get(candidate.lineage_feature_name)
            if item is None:
                raise FundamentalsSourceError(
                    f"{candidate.interface_column} has a value without matching feature lineage"
                )
            source_accns = str(item.get("source_accns") or "")
            flags = str(item.get("normalization_flags") or "")
            period_end = pd.Timestamp(item.get("period_end") or row.latest_quarterly_period_end)
            available_at = pd.Timestamp(row.available_at_ts)
            records.append(
                {
                    "ticker": str(row.ticker),
                    "cik": str(row.cik),
                    "sector": str(row.gics_sector),
                    "feature_id": candidate.concept_id,
                    "interface_column": candidate.interface_column,
                    "variable_type": candidate.variable_type,
                    "period_semantics": candidate.period_semantics,
                    "unit": candidate.unit,
                    "period_end": period_end.normalize(),
                    "available_at_ts": available_at,
                    "accession_number": str(row.fundamental_filing_accession_number),
                    "form": str(row.fundamental_filing_form_type),
                    "value": float(value),
                    "source_accns": source_accns,
                    "source_concepts": str(item.get("source_concepts") or ""),
                    "normalization_flags": flags,
                    "availability_precision": str(row.availability_precision),
                    "is_certified_reliable": not any(
                        token in flags.lower()
                        for token in ("unreliable", "invalid", "conflict", "ambiguous")
                    ),
                    "is_amendment_component": "amendment_component" in flags.lower(),
                    "split": _split_name(available_at, split),
                }
            )
    events = pd.DataFrame.from_records(records)
    if events.empty:
        raise FundamentalsSourceError("candidate audit produced no fundamental events")
    if events.duplicated(list(LOGICAL_EVENT_KEY)).any():
        raise FundamentalsSourceError("logical fundamental event key is not unique")
    version_group = ["ticker", "cik", "feature_id", "period_end"]
    events = events.sort_values([*version_group, "available_at_ts", "accession_number"])
    events["version_number"] = events.groupby(version_group, dropna=False).cumcount() + 1
    events["is_first_publication"] = events["version_number"].eq(1)
    events["previous_value"] = events.groupby(version_group, dropna=False)["value"].shift(1)
    events["is_restatement"] = events["previous_value"].notna() & events["value"].ne(
        events["previous_value"]
    )
    return events.reset_index(drop=True)


def audit_features(
    interface: pd.DataFrame,
    events: pd.DataFrame,
    split: ChronologicalSplitConfig,
) -> pd.DataFrame:
    """Rank feature coverage using train only; later splits are warnings."""

    wide = interface.copy()
    wide["available_at_ts"] = pd.to_datetime(wide["available_at_ts"], utc=True)
    split_masks = {
        "train": wide["available_at_ts"].dt.date.between(split.train_start, split.train_end),
        "validation": wide["available_at_ts"].dt.date.between(
            split.validation_start, split.validation_end
        ),
        "test": wide["available_at_ts"].dt.date.between(split.test_start, split.test_end),
    }
    rows: list[dict[str, Any]] = []
    for candidate in CANDIDATE_MAGNITUDES:
        row: dict[str, Any] = {
            "feature_id": candidate.concept_id,
            "display_name": candidate.display_name,
            "interface_column": candidate.interface_column,
            "variable_type": candidate.variable_type,
            "period_semantics": candidate.period_semantics,
            "unit": candidate.unit,
            "sign_policy": candidate.sign_policy,
            "source_concept_family": candidate.source_concept_family,
        }
        for split_name, mask in split_masks.items():
            denominator = int(mask.sum())
            row[f"{split_name}_event_coverage"] = (
                float(wide.loc[mask, candidate.interface_column].notna().mean())
                if denominator
                else 0.0
            )
            split_wide = wide.loc[mask, ["ticker", "cik", candidate.interface_column]]
            pairs = split_wide[["ticker", "cik"]].drop_duplicates()
            present = split_wide.loc[
                split_wide[candidate.interface_column].notna(), ["ticker", "cik"]
            ].drop_duplicates()
            row[f"{split_name}_pair_coverage"] = len(present) / len(pairs) if len(pairs) else 0.0
        feature_events = events.loc[events["feature_id"] == candidate.concept_id]
        train_events = feature_events.loc[feature_events["split"] == "train"]
        row["train_reliable_pct"] = (
            float(train_events["is_certified_reliable"].mean()) if len(train_events) else 0.0
        )
        row["train_restatements"] = int(train_events["is_restatement"].sum())
        row["train_amendment_components"] = int(train_events["is_amendment_component"].sum())
        row["train_score"] = 100 * (
            0.7 * row["train_event_coverage"] + 0.3 * row["train_pair_coverage"]
        )
        rows.append(row)
    return (
        pd.DataFrame(rows)
        .sort_values(["train_score", "feature_id"], ascending=[False, True])
        .reset_index(drop=True)
    )


def _overlaps_train(start: object, end: object, split: ChronologicalSplitConfig) -> bool:
    start_day = pd.Timestamp(start).date()
    end_day = date.max if pd.isna(end) else pd.Timestamp(end).date()
    return start_day <= split.train_end and end_day >= split.train_start


def audit_companies(
    bundle: CertifiedSecBundle,
    events: pd.DataFrame,
    split: ChronologicalSplitConfig,
    selected_feature_ids: tuple[str, ...] = PROPOSED_MAGNITUDE_IDS,
) -> pd.DataFrame:
    """Rank ticker/CIK identities from train only and attach later-split warnings."""

    if len(selected_feature_ids) != 10 or not set(selected_feature_ids).issubset(CANDIDATES_BY_ID):
        raise ValueError("company audit requires exactly ten known candidate features")
    interface = bundle.interface.copy()
    interface["available_at_ts"] = pd.to_datetime(interface["available_at_ts"], utc=True)
    interface["cik"] = interface["cik"].astype("string")
    selected_columns = [CANDIDATES_BY_ID[key].interface_column for key in selected_feature_ids]
    ticker_cik_counts = interface.groupby("ticker")["cik"].nunique()
    cik_ticker_counts = interface.groupby("cik")["ticker"].nunique()
    membership = bundle.membership_pit.copy()
    membership["cik"] = membership["cik"].astype("string")
    membership["valid_from"] = pd.to_datetime(membership["valid_from"])
    membership["valid_to"] = pd.to_datetime(membership["valid_to"])

    train_start_ts = pd.Timestamp(split.train_start, tz="UTC")
    train_end_ts = pd.Timestamp(split.train_end, tz="UTC") + pd.Timedelta(days=1) - pd.Timedelta(
        microseconds=1
    )
    full_train_days = max(1, (split.train_end - split.train_start).days)
    rows: list[dict[str, Any]] = []
    for (ticker, cik), group in interface.groupby(["ticker", "cik"], sort=True):
        train = group.loc[
            group["available_at_ts"].between(train_start_ts, train_end_ts, inclusive="both")
        ]
        if train.empty:
            continue
        validation = group.loc[
            group["available_at_ts"].dt.date.between(
                split.validation_start, split.validation_end
            )
        ]
        test = group.loc[
            group["available_at_ts"].dt.date.between(split.test_start, split.test_end)
        ]
        feature_coverages = {
            feature_id: float(train[CANDIDATES_BY_ID[feature_id].interface_column].notna().mean())
            for feature_id in selected_feature_ids
        }
        first_train = train["available_at_ts"].min()
        last_train = train["available_at_ts"].max()
        train_span_days = (last_train.date() - first_train.date()).days
        span_score = min(1.0, max(0.0, train_span_days / full_train_days))
        expected_quarters = max(1, round(train_span_days / 91.31) + 1)
        filing_density = min(1.0, len(train) / expected_quarters)
        train_event_cells = events.loc[
            (events["ticker"] == ticker)
            & (events["cik"] == str(cik))
            & events["feature_id"].isin(selected_feature_ids)
            & (events["split"] == "train")
        ]
        reliable_pct = (
            float(train_event_cells["is_certified_reliable"].mean())
            if len(train_event_cells)
            else 0.0
        )
        has_both_forms = {"10-Q", "10-K"}.issubset(set(train["fundamental_filing_form_type"]))
        mean_coverage = sum(feature_coverages.values()) / len(feature_coverages)
        train_score = 100 * (
            0.55 * mean_coverage
            + 0.15 * span_score
            + 0.15 * filing_density
            + 0.10 * reliable_pct
            + 0.05 * float(has_both_forms)
        )
        membership_rows = membership.loc[
            (membership["ticker"] == ticker) & (membership["cik"] == str(cik))
        ]
        historical_train_member = any(
            _overlaps_train(item.valid_from, item.valid_to, split)
            for item in membership_rows.itertuples(index=False)
        )
        row: dict[str, Any] = {
            "ticker": ticker,
            "cik": str(cik),
            "sector": str(train["gics_sector"].mode().iat[0]),
            "train_first_available": first_train,
            "train_last_available": last_train,
            "train_events": len(train),
            "train_10q": int((train["fundamental_filing_form_type"] == "10-Q").sum()),
            "train_10k": int((train["fundamental_filing_form_type"] == "10-K").sum()),
            "train_mean_feature_coverage": mean_coverage,
            "train_reliable_pct": reliable_pct,
            "train_restatements": int(train_event_cells["is_restatement"].sum()),
            "train_amendment_components": int(
                train_event_cells["is_amendment_component"].sum()
            ),
            "ticker_has_multiple_ciks": int(ticker_cik_counts.loc[ticker] > 1),
            "cik_has_multiple_tickers": int(cik_ticker_counts.loc[str(cik)] > 1),
            "historical_train_member": bool(historical_train_member),
            "validation_events_warning": len(validation),
            "test_events_warning": len(test),
            "validation_feature_coverage_warning": float(
                validation[selected_columns].notna().mean().mean()
            )
            if len(validation)
            else 0.0,
            "test_feature_coverage_warning": float(test[selected_columns].notna().mean().mean())
            if len(test)
            else 0.0,
            "train_score": train_score,
        }
        row.update({f"train_{key}_coverage": value for key, value in feature_coverages.items()})
        rows.append(row)
    return (
        pd.DataFrame(rows)
        .sort_values(["sector", "train_score", "ticker"], ascending=[True, False, True])
        .reset_index(drop=True)
    )


def build_fundamentals_audit(
    bundle: CertifiedSecBundle,
    split: ChronologicalSplitConfig,
) -> FundamentalsAudit:
    """Build the complete non-frozen audit without writing product datasets."""

    interface_before = bundle.interface.copy(deep=True)
    events = build_candidate_event_table(bundle.interface, split)
    feature_audit = audit_features(bundle.interface, events, split)
    company_audit = audit_companies(bundle, events, split)
    proposed: dict[str, tuple[tuple[str, str], ...]] = {}
    for sector in ("Energy", "Utilities"):
        eligible = company_audit.loc[
            (company_audit["sector"] == sector)
            & (~company_audit["ticker_has_multiple_ciks"].astype(bool))
            & company_audit["historical_train_member"].astype(bool)
        ]
        proposed[sector] = tuple(
            eligible.head(6)[["ticker", "cik"]].itertuples(index=False, name=None)
        )
        if len(proposed[sector]) != 6:
            raise FundamentalsSourceError(f"cannot propose six continuous {sector} identities")
    proposed_pairs = set((*proposed["Energy"], *proposed["Utilities"]))
    matrix = company_audit.loc[
        company_audit[["ticker", "cik"]]
        .apply(tuple, axis=1)
        .isin(proposed_pairs),
        [
            "ticker",
            "cik",
            "sector",
            *[f"train_{feature_id}_coverage" for feature_id in PROPOSED_MAGNITUDE_IDS],
        ],
    ].sort_values(["sector", "ticker"])
    pd.testing.assert_frame_equal(bundle.interface, interface_before)
    return FundamentalsAudit(
        long_events=events,
        feature_audit=feature_audit,
        company_audit=company_audit,
        coverage_matrix=matrix.reset_index(drop=True),
        proposed_energy=proposed["Energy"],
        proposed_utilities=proposed["Utilities"],
    )
