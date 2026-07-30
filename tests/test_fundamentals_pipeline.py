"""Frozen fundamentals registry and native filing-event pipeline tests."""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

from synthfinance.data.fundamentals_adapter import (
    CertifiedSecBundle,
    SecSourcePaths,
    fingerprint_sec_assets,
)
from synthfinance.data.fundamentals_pipeline import (
    LOGICAL_KEY,
    FundamentalsBuildError,
    build_fundamentals_pilot_artifacts,
)
from synthfinance.data.fundamentals_registry import (
    APPROVED_COMPANIES,
    APPROVED_FEATURE_COLUMNS,
    FundamentalsRegistry,
    fundamentals_registry_hash,
    load_fundamentals_registry,
)
from synthfinance.data.splits import ChronologicalSplitConfig
from synthfinance.settings import PROJECT_ROOT


def _splits() -> ChronologicalSplitConfig:
    return ChronologicalSplitConfig(
        train_start="2009-05-07",
        train_end="2018-12-31",
        validation_start="2019-01-01",
        validation_end="2021-12-31",
        test_start="2022-01-01",
        test_end="2026-01-23",
        embargo_sessions=20,
    )


def _lineage(
    registry: FundamentalsRegistry,
    *,
    period_end: str,
    available: str,
    accession: str,
    amendment: bool = False,
) -> str:
    return json.dumps(
        [
            {
                "feature_name": feature.lineage_feature_name,
                "period_end": period_end,
                "available_at_ts": available,
                "source_accns": accession,
                "source_concepts": feature.feature_id,
                "normalization_flags": "amendment_component" if amendment else "",
            }
            for feature in registry.features
        ]
    )


def _interface(registry: FundamentalsRegistry) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    dates = (
        ("2018-03-31", "2018-05-01T16:00:00Z", "10-Q"),
        ("2020-03-31", "2020-05-01T16:00:00Z", "10-Q"),
        ("2023-03-31", "2023-05-01T16:00:00Z", "10-Q"),
    )
    for company_index, company in enumerate(registry.companies, start=1):
        for date_index, (period_end, available, form) in enumerate(dates, start=1):
            accession = f"{company.cik}-{date_index}"
            row: dict[str, object] = {
                "ticker": company.ticker,
                "cik": company.cik,
                "gics_sector": company.sector,
                "available_at_ts": available,
                "availability_precision": "timestamp",
                "fundamental_filing_accession_number": accession,
                "fundamental_filing_form_type": form,
                "latest_quarterly_period_end": period_end,
                "quarterly_feature_lineage_json": _lineage(
                    registry,
                    period_end=period_end,
                    available=available,
                    accession=accession,
                ),
            }
            for feature_index, feature in enumerate(registry.features, start=1):
                value = float(company_index * 100 + date_index * 10 + feature_index)
                if feature.feature_id == "capex" and company_index == 1:
                    value *= -1
                row[feature.source_column] = value
            if company.ticker == "HAL" and date_index == 2:
                row["quarterly_long_term_debt_usd"] = float("nan")
            rows.append(row)
    first = registry.companies[0]
    amendment_accession = f"{first.cik}-1A"
    amendment = dict(rows[0])
    amendment["available_at_ts"] = "2018-05-15T16:00:00Z"
    amendment["fundamental_filing_accession_number"] = amendment_accession
    amendment["fundamental_filing_form_type"] = "10-Q/A"
    amendment["quarterly_feature_lineage_json"] = _lineage(
        registry,
        period_end="2018-03-31",
        available="2018-05-15T16:00:00Z",
        accession=amendment_accession,
        amendment=True,
    )
    amendment["quarterly_assets_usd"] = float(amendment["quarterly_assets_usd"]) + 1
    rows.append(amendment)
    out_of_cutoff = dict(rows[0])
    out_of_cutoff["available_at_ts"] = "2026-05-01T16:00:00Z"
    out_of_cutoff["latest_quarterly_period_end"] = "2026-03-31"
    out_of_cutoff["fundamental_filing_accession_number"] = f"{first.cik}-4"
    out_of_cutoff["quarterly_feature_lineage_json"] = _lineage(
        registry,
        period_end="2026-03-31",
        available="2026-05-01T16:00:00Z",
        accession=f"{first.cik}-4",
    )
    rows.append(out_of_cutoff)
    unselected = dict(rows[0])
    unselected["ticker"] = "ZZZ"
    unselected["cik"] = "9999999999"
    rows.append(unselected)
    return pd.DataFrame(rows)


def _source_paths(tmp_path: Path) -> SecSourcePaths:
    tmp_path.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for name in (
        "model_interface",
        "model_feature_contract",
        "eligible_universe",
        "membership_pit",
        "model_quality",
        "final_certification",
    ):
        path = tmp_path / f"{name}.fixture"
        path.write_text(f"{name}\n", encoding="utf-8")
        paths[name] = path
    return SecSourcePaths(root=tmp_path, **paths)


def _bundle(tmp_path: Path, registry: FundamentalsRegistry) -> CertifiedSecBundle:
    interface = _interface(registry)
    identities = pd.DataFrame(
        [
            {
                "ticker": company.ticker,
                "cik": company.cik,
                "gics_sector": company.sector,
            }
            for company in registry.companies
        ]
    )
    paths = _source_paths(tmp_path)
    fingerprints = fingerprint_sec_assets(paths)
    return CertifiedSecBundle(
        paths=paths,
        interface=interface,
        feature_contract={
            "trainable_feature_columns": list(APPROVED_FEATURE_COLUMNS),
        },
        eligible_universe=identities.assign(is_model_eligible=True),
        membership_pit=identities.assign(
            valid_from=pd.Timestamp("2009-01-01"),
            valid_to=pd.NaT,
        ),
        model_quality={"model_readiness": "ELIGIBLE_WITH_WARNINGS"},
        final_certification={"status": "CERTIFIED"},
        fingerprints=fingerprints,
    )


def _registry_with_fixture_hashes(
    registry: FundamentalsRegistry,
    bundle: CertifiedSecBundle,
) -> FundamentalsRegistry:
    payload = registry.model_dump(mode="json")
    actual = fingerprint_sec_assets(bundle.paths)
    payload["source"]["interface_sha256"] = actual["model_interface"].sha256
    payload["source"]["feature_contract_sha256"] = actual[
        "model_feature_contract"
    ].sha256
    return FundamentalsRegistry.model_validate(payload)


def test_registry_freezes_exact_approved_selection() -> None:
    registry = load_fundamentals_registry()

    assert len(registry.companies) == 12
    assert {(item.ticker, item.cik, item.sector) for item in registry.companies} == (
        APPROVED_COMPANIES
    )
    assert [item.source_column for item in registry.features] == list(
        APPROVED_FEATURE_COLUMNS
    )
    assert sum(item.sector == "Energy" for item in registry.companies) == 6
    assert sum(item.sector == "Utilities" for item in registry.companies) == 6
    assert {"OKE", "HAL", "AEP"}.issubset({item.ticker for item in registry.companies})
    assert not {"NOV", "HP", "PCG"} & {item.ticker for item in registry.companies}
    assert not {"liabilities", "free_cash_flow"} & {
        item.feature_id for item in registry.features
    }
    assert len(fundamentals_registry_hash(registry)) == 64


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda payload: payload["companies"].pop(), "exact 12"),
        (
            lambda payload: payload["companies"][0].update(
                {"sector": "Utilities"}
            ),
            "exact 12",
        ),
        (
            lambda payload: payload["companies"][0].update(
                {"ticker": "NOV", "cik": "0001021860"}
            ),
            "exact 12",
        ),
        (lambda payload: payload["features"].pop(), "exact ten"),
        (
            lambda payload: payload["features"][0].update(
                {
                    "feature_id": "liabilities",
                    "source_column": "quarterly_liabilities_usd",
                    "lineage_feature_name": "liabilities_usd",
                }
            ),
            "exact ten",
        ),
        (
            lambda payload: payload["features"][0].update(
                {
                    "feature_id": "free_cash_flow",
                    "source_column": "quarterly_free_cash_flow_usd",
                    "lineage_feature_name": "free_cash_flow_usd",
                }
            ),
            "exact ten",
        ),
    ],
)
def test_registry_rejects_selection_drift(mutation: object, message: str) -> None:
    payload = load_fundamentals_registry().model_dump(mode="json")
    mutation(payload)  # type: ignore[operator]
    with pytest.raises(ValidationError, match=message):
        FundamentalsRegistry.model_validate(payload)


def test_native_pipeline_preserves_sign_missing_policy_and_versions(
    tmp_path: Path,
) -> None:
    base_registry = load_fundamentals_registry()
    source = _bundle(tmp_path / "source", base_registry)
    registry = _registry_with_fixture_hashes(base_registry, source)
    source_before = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in source.paths.assets().items()
    }
    output_dir = tmp_path / "outputs"
    sample_path = tmp_path / "sample.csv"
    bundle_dir = tmp_path / "bundle"
    result = build_fundamentals_pilot_artifacts(
        bundle=source,
        registry=registry,
        split_config=_splits(),
        output_dir=output_dir,
        sample_path=sample_path,
        bundle_dir=bundle_dir,
        registry_path=PROJECT_ROOT / "configs" / "data" / "fundamentals_pilot.yaml",
        contract_version="test",
        project_config_hash="0" * 64,
    )

    assert set(result.native_datasets) == {
        "fundamentals_energy_native.parquet",
        "fundamentals_utilities_native.parquet",
    }
    assert all(frame["ticker"].nunique() == 6 for frame in result.native_datasets.values())
    assert result.observations["feature_id"].nunique() == 10
    assert "ZZZ" not in set(result.observations["ticker"])
    assert result.observations["period_end"].max().date() <= registry.period_end
    assert not result.observations["value"].isna().any()
    assert not result.observations["is_imputed"].any()
    assert not result.observations["is_interpolated"].any()
    assert (result.observations["native_frequency"] != "daily").all()
    assert (
        result.observations.loc[result.observations["feature_id"] == "capex", "value"] < 0
    ).any()
    assert result.observations["period_start"].isna().equals(
        result.observations["feature_type"].eq("stock")
    )
    assert not result.observations.duplicated(list(LOGICAL_KEY)).any()
    assert result.observations["is_amendment"].any()
    assert result.observations["is_restatement"].any()
    assert result.quality["status"] == "CERTIFIED"
    assert all(result.quality["invariants"][name] for name in (
        "exactly_12_companies",
        "exactly_10_features",
        "sector_distribution_6_6",
        "cik_is_text",
        "timestamps_are_utc",
        "groups_are_separate",
        "source_unchanged",
        "outputs_ignored_by_git",
    ))
    assert result.quality["invariants"]["logical_key_duplicates"] == 0
    hal_debt = next(
        item
        for item in result.quality["company_feature_quality"]
        if item["ticker"] == "HAL" and item["feature_id"] == "long_term_debt"
    )
    assert hal_debt["coverage_by_split"]["validation"] < 1
    assert hal_debt["nulls"] == 0
    assert len(result.quality["company_feature_quality"]) == 120
    assert len(result.sample) == 120
    assert sample_path.is_file()
    assert (bundle_dir / "SHA256SUMS.txt").is_file()
    assert {path.name for path in output_dir.iterdir()} == {
        "fundamentals_energy_native.parquet",
        "fundamentals_utilities_native.parquet",
        "fundamentals_native_quality.json",
        "fundamentals_native_manifest.json",
    }
    manifest = json.loads(
        (output_dir / "fundamentals_native_manifest.json").read_text(encoding="utf-8")
    )
    for filename in (
        "fundamentals_energy_native.parquet",
        "fundamentals_utilities_native.parquet",
        "fundamentals_native_quality.json",
    ):
        assert len(manifest["files"][filename]["sha256"]) == 64
    source_after = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in source.paths.assets().items()
    }
    assert source_before == source_after


def test_pipeline_rejects_company_without_usable_test_data(tmp_path: Path) -> None:
    base_registry = load_fundamentals_registry()
    source = _bundle(tmp_path / "source", base_registry)
    first = base_registry.companies[0]
    interface = source.interface.loc[
        ~(
            (source.interface["ticker"] == first.ticker)
            & source.interface["available_at_ts"].astype(str).str.startswith("2023")
        )
    ]
    source = replace(source, interface=interface)
    registry = _registry_with_fixture_hashes(base_registry, source)

    with pytest.raises(
        FundamentalsBuildError,
        match="no usable company observations in test",
    ):
        build_fundamentals_pilot_artifacts(
            bundle=source,
            registry=registry,
            split_config=_splits(),
            output_dir=tmp_path / "outputs",
            sample_path=tmp_path / "sample.csv",
            bundle_dir=tmp_path / "bundle",
            registry_path=PROJECT_ROOT / "configs" / "data" / "fundamentals_pilot.yaml",
            contract_version="test",
            project_config_hash="0" * 64,
        )


def test_repository_native_outputs_are_ignored() -> None:
    for filename in (
        "fundamentals_energy_native.parquet",
        "fundamentals_utilities_native.parquet",
        "fundamentals_native_quality.json",
        "fundamentals_native_manifest.json",
    ):
        path = PROJECT_ROOT / "data" / "processed" / "fundamentals" / "native" / filename
        result = subprocess.run(
            ["git", "check-ignore", "--quiet", str(path)],
            cwd=PROJECT_ROOT,
            check=False,
        )
        assert result.returncode == 0
