"""Train-only ranking and event-version preservation tests."""

from __future__ import annotations

import json
from datetime import date

import pandas as pd

from synthfinance.data.fundamentals_adapter import CertifiedSecBundle, SecSourcePaths
from synthfinance.data.fundamentals_selection import (
    CANDIDATE_MAGNITUDES,
    LOGICAL_EVENT_KEY,
    PROPOSED_MAGNITUDE_IDS,
    audit_companies,
    build_candidate_event_table,
    build_fundamentals_audit,
)
from synthfinance.data.splits import ChronologicalSplitConfig


def _splits() -> ChronologicalSplitConfig:
    return ChronologicalSplitConfig(
        train_start=date(2010, 1, 1),
        train_end=date(2018, 12, 31),
        validation_start=date(2019, 1, 1),
        validation_end=date(2021, 12, 31),
        test_start=date(2022, 1, 1),
        test_end=date(2026, 1, 23),
        embargo_sessions=20,
    )


def _row(
    ticker: str,
    cik: str,
    sector: str,
    available: str,
    accession: str,
    period_end: str,
    *,
    value_scale: float = 1.0,
    flags: str = "",
    missing: set[str] | None = None,
) -> dict[str, object]:
    missing = missing or set()
    row: dict[str, object] = {
        "ticker": ticker,
        "cik": cik,
        "gics_sector": sector,
        "available_at_ts": pd.Timestamp(available, tz="UTC"),
        "availability_precision": "timestamp",
        "fundamental_filing_accession_number": accession,
        "fundamental_filing_form_type": "10-K" if "-K" in accession else "10-Q",
        "latest_quarterly_period_end": pd.Timestamp(period_end),
    }
    lineage: list[dict[str, object]] = []
    for index, candidate in enumerate(CANDIDATE_MAGNITUDES, start=1):
        if candidate.concept_id in missing:
            row[candidate.interface_column] = float("nan")
            continue
        row[candidate.interface_column] = value_scale * index
        lineage.append(
            {
                "feature_name": candidate.lineage_feature_name,
                "period_end": period_end,
                "available_at_ts": pd.Timestamp(available, tz="UTC").isoformat(),
                "source_accns": accession,
                "source_concepts": candidate.source_concept_family,
                "normalization_flags": flags,
            }
        )
    row["quarterly_feature_lineage_json"] = json.dumps(lineage)
    return row


def _bundle(interface: pd.DataFrame) -> CertifiedSecBundle:
    identities = interface[["ticker", "cik", "gics_sector"]].drop_duplicates()
    eligible = identities.rename(columns={"gics_sector": "gics_sector"}).assign(
        is_model_eligible=True
    )
    membership = identities.assign(
        valid_from=pd.Timestamp("2009-01-01"),
        valid_to=pd.NaT,
    )
    dummy_paths = SecSourcePaths(
        root=pd.NA,  # type: ignore[arg-type]
        model_interface=pd.NA,  # type: ignore[arg-type]
        model_feature_contract=pd.NA,  # type: ignore[arg-type]
        eligible_universe=pd.NA,  # type: ignore[arg-type]
        membership_pit=pd.NA,  # type: ignore[arg-type]
        model_quality=pd.NA,  # type: ignore[arg-type]
        final_certification=pd.NA,  # type: ignore[arg-type]
    )
    return CertifiedSecBundle(
        paths=dummy_paths,
        interface=interface,
        feature_contract={},
        eligible_universe=eligible,
        membership_pit=membership,
        model_quality={},
        final_certification={},
        fingerprints={},
    )


def test_restatements_remain_distinct_logical_events() -> None:
    interface = pd.DataFrame(
        [
            _row("AAA", "0000000001", "Energy", "2018-02-01", "A-Q", "2017-12-31"),
            _row(
                "AAA",
                "0000000001",
                "Energy",
                "2018-03-01",
                "A-Q/A",
                "2017-12-31",
                value_scale=2.0,
                flags="amendment_component",
            ),
        ]
    )

    events = build_candidate_event_table(interface, _splits())
    assets = events.loc[events["feature_id"] == "assets"]

    assert len(assets) == 2
    assert not assets.duplicated(list(LOGICAL_EVENT_KEY)).any()
    assert assets["version_number"].tolist() == [1, 2]
    assert assets["is_first_publication"].tolist() == [True, False]
    assert assets["is_restatement"].tolist() == [False, True]
    assert assets["is_amendment_component"].tolist() == [False, True]


def test_company_score_ignores_validation_and_test_values() -> None:
    base_rows = [
        _row("AAA", "0000000001", "Energy", "2018-02-01", "A-K", "2017-12-31"),
        _row("AAA", "0000000001", "Energy", "2018-05-01", "B-Q", "2018-03-31"),
        _row("AAA", "0000000001", "Energy", "2020-02-01", "C-K", "2019-12-31"),
        _row("AAA", "0000000001", "Energy", "2023-02-01", "D-K", "2022-12-31"),
    ]
    changed_rows = [
        *base_rows[:2],
        _row(
            "AAA",
            "0000000001",
            "Energy",
            "2020-02-01",
            "C-K",
            "2019-12-31",
            missing=set(PROPOSED_MAGNITUDE_IDS),
        ),
        _row(
            "AAA",
            "0000000001",
            "Energy",
            "2023-02-01",
            "D-K",
            "2022-12-31",
            missing=set(PROPOSED_MAGNITUDE_IDS),
        ),
    ]
    first = pd.DataFrame(base_rows)
    second = pd.DataFrame(changed_rows)
    first_events = build_candidate_event_table(first, _splits())
    second_events = build_candidate_event_table(second, _splits())

    first_audit = audit_companies(_bundle(first), first_events, _splits())
    second_audit = audit_companies(_bundle(second), second_events, _splits())

    assert first_audit.loc[0, "train_score"] == second_audit.loc[0, "train_score"]
    assert (
        first_audit.loc[0, "validation_feature_coverage_warning"]
        != second_audit.loc[0, "validation_feature_coverage_warning"]
    )
    assert (
        first_audit.loc[0, "test_feature_coverage_warning"]
        != second_audit.loc[0, "test_feature_coverage_warning"]
    )


def test_complete_audit_proposes_six_per_sector_without_mutation() -> None:
    rows: list[dict[str, object]] = []
    for sector, prefix in (("Energy", "E"), ("Utilities", "U")):
        for index in range(6):
            rows.extend(
                [
                    _row(
                        f"{prefix}{index}",
                        f"{index + (1 if prefix == 'E' else 101):010d}",
                        sector,
                        "2017-02-01",
                        f"{prefix}{index}-K",
                        "2016-12-31",
                    ),
                    _row(
                        f"{prefix}{index}",
                        f"{index + (1 if prefix == 'E' else 101):010d}",
                        sector,
                        "2017-05-01",
                        f"{prefix}{index}-Q",
                        "2017-03-31",
                    ),
                ]
            )
    interface = pd.DataFrame(rows)
    before = interface.copy(deep=True)

    audit = build_fundamentals_audit(_bundle(interface), _splits())

    assert len(audit.proposed_energy) == 6
    assert len(audit.proposed_utilities) == 6
    assert set(audit.coverage_matrix["sector"]) == {"Energy", "Utilities"}
    assert not audit.long_events["value"].isna().any()
    pd.testing.assert_frame_equal(interface, before)
