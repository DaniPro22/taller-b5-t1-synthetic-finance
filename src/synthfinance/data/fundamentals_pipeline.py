"""Build certified native filing-event datasets from the read-only SEC interface."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from synthfinance.data.fundamentals_adapter import (
    CertifiedSecBundle,
    fingerprint_sec_assets,
)
from synthfinance.data.fundamentals_registry import (
    FeatureSpec,
    FundamentalsRegistry,
    fundamentals_registry_hash,
)
from synthfinance.data.pit import conservative_date_available_at
from synthfinance.data.splits import ChronologicalSplitConfig
from synthfinance.settings import PROJECT_ROOT

LOGICAL_KEY = (
    "ticker",
    "cik",
    "feature_id",
    "period_end",
    "available_at_ts",
    "accession_number",
)

OUTPUT_FILENAMES = (
    "fundamentals_energy_native.parquet",
    "fundamentals_utilities_native.parquet",
    "fundamentals_native_quality.json",
    "fundamentals_native_manifest.json",
)


class FundamentalsBuildError(RuntimeError):
    """Raised when the frozen fundamentals pilot cannot be certified."""


@dataclass(frozen=True)
class FundamentalsBuildResult:
    """Certified outputs and audit evidence from one deterministic build."""

    observations: pd.DataFrame
    native_datasets: dict[str, pd.DataFrame]
    quality: dict[str, Any]
    manifest: dict[str, Any]
    sample: pd.DataFrame
    bundle_dir: Path


def _canonical_hash(payload: Any) -> str:
    serialized = json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _lineage_items(value: object) -> list[dict[str, Any]]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise FundamentalsBuildError("invalid quarterly_feature_lineage_json") from exc
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise FundamentalsBuildError("quarterly_feature_lineage_json must contain objects")
    return value


def _canonical_lineage(value: object) -> str:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True, default=str)


def _split_name(timestamp: pd.Timestamp, split: ChronologicalSplitConfig) -> str:
    value = timestamp.date()
    if split.train_start <= value <= split.train_end:
        return "train"
    if split.validation_start <= value <= split.validation_end:
        return "validation"
    if split.test_start <= value <= split.test_end:
        return "test"
    return "outside"


def _flow_period_start(period_end: pd.Timestamp, feature: FeatureSpec) -> object:
    if feature.feature_type == "stock":
        return pd.NaT
    return period_end.to_period("Q").start_time.normalize()


def _source_accession(item: dict[str, Any], fallback: str) -> str:
    source = str(item.get("source_accns") or "").strip()
    if not source:
        return fallback
    accessions = [value.strip() for value in source.replace(",", "|").split("|") if value.strip()]
    if not accessions:
        return fallback
    return "|".join(dict.fromkeys(accessions))


def _build_long_observations(
    bundle: CertifiedSecBundle,
    registry: FundamentalsRegistry,
    split: ChronologicalSplitConfig,
) -> tuple[pd.DataFrame, int]:
    interface = bundle.interface.copy(deep=True)
    interface["cik"] = interface["cik"].astype("string")
    interface["available_at_ts"] = pd.to_datetime(interface["available_at_ts"], utc=True)
    selected = registry.company_map()
    mask = interface[["ticker", "cik"]].apply(tuple, axis=1).isin(selected)
    source = interface.loc[mask].copy()
    observed_pairs = set(source[["ticker", "cik"]].apply(tuple, axis=1))
    if observed_pairs != set(selected):
        missing = sorted(set(selected).difference(observed_pairs))
        raise FundamentalsBuildError(f"approved identities absent from SEC interface: {missing}")

    for (ticker, cik), spec in selected.items():
        sectors = set(
            source.loc[(source["ticker"] == ticker) & (source["cik"] == cik), "gics_sector"]
        )
        if sectors != {spec.sector}:
            raise FundamentalsBuildError(
                f"{ticker}/{cik}: SEC sector {sorted(sectors)} differs from frozen {spec.sector}"
            )

    allowlist = set(bundle.feature_contract["trainable_feature_columns"])
    selected_columns = {item.source_column for item in registry.features}
    if not selected_columns.issubset(allowlist):
        missing = sorted(selected_columns.difference(allowlist))
        raise FundamentalsBuildError(f"frozen feature columns are not allowlisted: {missing}")

    eligible = bundle.eligible_universe.copy()
    eligible["cik"] = eligible["cik"].astype("string")
    membership = bundle.membership_pit.copy()
    membership["cik"] = membership["cik"].astype("string")
    for ticker, cik in selected:
        eligible_rows = eligible.loc[(eligible["ticker"] == ticker) & (eligible["cik"] == cik)]
        if eligible_rows.empty or not bool(eligible_rows["is_model_eligible"].all()):
            raise FundamentalsBuildError(
                f"{ticker}/{cik}: not model-eligible in certified universe"
            )
        if membership.loc[
            (membership["ticker"] == ticker) & (membership["cik"] == cik)
        ].empty:
            raise FundamentalsBuildError(f"{ticker}/{cik}: absent from certified PIT membership")

    accession_form = (
        interface[
            [
                "fundamental_filing_accession_number",
                "fundamental_filing_form_type",
            ]
        ]
        .drop_duplicates("fundamental_filing_accession_number", keep="last")
        .set_index("fundamental_filing_accession_number")["fundamental_filing_form_type"]
        .astype(str)
        .to_dict()
    )
    adverse = tuple(
        token.lower()
        for token in registry.reliability_policy.reliable_when_present_and_flags_exclude
    )
    records: list[dict[str, Any]] = []
    for row in source.itertuples(index=False):
        all_lineage = _lineage_items(row.quarterly_feature_lineage_json)
        lineage_by_feature = {
            str(item.get("feature_name")): item for item in all_lineage
        }
        identity = selected[(str(row.ticker), str(row.cik))]
        current_accession = str(row.fundamental_filing_accession_number)
        for feature in registry.features:
            value = getattr(row, feature.source_column)
            if pd.isna(value):
                continue
            item = lineage_by_feature.get(feature.lineage_feature_name)
            if item is None:
                raise FundamentalsBuildError(
                    f"{row.ticker}/{feature.feature_id}: value lacks feature-level lineage"
                )
            period_end = pd.Timestamp(item.get("period_end")).normalize()
            available_at = pd.to_datetime(item.get("available_at_ts"), utc=True)
            if pd.isna(period_end) or pd.isna(available_at):
                raise FundamentalsBuildError(
                    f"{row.ticker}/{feature.feature_id}: invalid period or availability"
                )
            if not registry.period_start <= period_end.date() <= registry.period_end:
                continue
            if available_at > conservative_date_available_at(registry.period_end):
                continue
            accession = _source_accession(item, current_accession)
            source_forms = sorted(
                {
                    accession_form[source_accession]
                    for source_accession in accession.split("|")
                    if source_accession in accession_form
                }
            )
            form = (
                source_forms[-1]
                if len(source_forms) == 1
                else str(row.fundamental_filing_form_type)
            )
            flags = str(item.get("normalization_flags") or "")
            reliable = not any(token in flags.lower() for token in adverse)
            feature_lineage = _canonical_lineage(item)
            records.append(
                {
                    "ticker": str(row.ticker),
                    "cik": str(row.cik),
                    "sector": identity.sector,
                    "feature_id": feature.feature_id,
                    "source_column": feature.source_column,
                    "value": float(value),
                    "unit": feature.unit,
                    "feature_type": feature.feature_type,
                    "period_start": _flow_period_start(period_end, feature),
                    "period_end": period_end,
                    "available_at_ts": available_at,
                    "accession_number": accession,
                    "form": form,
                    "source_forms": "|".join(source_forms) or form,
                    "is_amendment": form.endswith("/A")
                    or "amendment_component" in flags.lower(),
                    "is_reliable": reliable,
                    "availability_precision": str(row.availability_precision),
                    "source": registry.source.source_name,
                    "source_concept": str(item.get("source_concepts") or ""),
                    "normalization_flags": flags,
                    "quarterly_feature_lineage_json": feature_lineage,
                    "lineage": _canonical_lineage(
                        {
                            "source_asset": "model_interface",
                            "source_column": feature.source_column,
                            "source_accession": accession,
                            "feature_lineage": item,
                        }
                    ),
                    "split": _split_name(available_at, split),
                    "native_frequency": "quarterly_filing_event",
                    "is_imputed": False,
                    "is_interpolated": False,
                }
            )
    observations = pd.DataFrame.from_records(records)
    if observations.empty:
        raise FundamentalsBuildError("no approved observations survive the frozen cutoff")

    sort_columns = [*LOGICAL_KEY, "value", "source_concept"]
    observations = observations.sort_values(sort_columns, kind="stable").reset_index(drop=True)
    duplicate_mask = observations.duplicated(list(LOGICAL_KEY), keep=False)
    repeated_states_collapsed = 0
    if duplicate_mask.any():
        conflicts = (
            observations.loc[duplicate_mask]
            .groupby(list(LOGICAL_KEY), dropna=False)["value"]
            .nunique(dropna=False)
        )
        if (conflicts > 1).any():
            raise FundamentalsBuildError("duplicate logical keys contain conflicting values")
        before = len(observations)
        observations = observations.drop_duplicates(list(LOGICAL_KEY), keep="first")
        repeated_states_collapsed = before - len(observations)

    version_group = ["ticker", "cik", "feature_id", "period_end"]
    observations = observations.sort_values(
        [*version_group, "available_at_ts", "accession_number"],
        kind="stable",
    ).reset_index(drop=True)
    observations["version_number"] = (
        observations.groupby(version_group, dropna=False).cumcount() + 1
    )
    observations["is_initial_publication"] = observations["version_number"].eq(1)
    observations["previous_value"] = observations.groupby(version_group, dropna=False)[
        "value"
    ].shift(1)
    observations["is_restatement"] = observations["previous_value"].notna() & observations[
        "value"
    ].ne(observations["previous_value"])
    observations["cik"] = observations["cik"].astype("string")
    observations["available_at_ts"] = pd.to_datetime(
        observations["available_at_ts"], utc=True
    )
    if observations.duplicated(list(LOGICAL_KEY)).any():
        raise FundamentalsBuildError("logical event keys remain duplicated")
    return observations, repeated_states_collapsed


def _expected_quarters(start: pd.Timestamp, end: pd.Timestamp) -> pd.PeriodIndex:
    return pd.period_range(start.to_period("Q"), end.to_period("Q"), freq="Q")


def _frame_hash(frame: pd.DataFrame) -> str:
    records = frame.sort_values(list(LOGICAL_KEY), kind="stable").to_dict(orient="records")
    return _canonical_hash(records)


def _source_coverage(
    bundle: CertifiedSecBundle,
    registry: FundamentalsRegistry,
    split: ChronologicalSplitConfig,
    ticker: str,
    cik: str,
    source_column: str,
) -> tuple[float, dict[str, float]]:
    source = bundle.interface.copy()
    source["cik"] = source["cik"].astype("string")
    source["available_at_ts"] = pd.to_datetime(source["available_at_ts"], utc=True)
    source = source.loc[(source["ticker"] == ticker) & (source["cik"] == cik)].copy()
    source = source.loc[
        source["available_at_ts"]
        <= conservative_date_available_at(registry.period_end)
    ]
    result: dict[str, float] = {}
    masks = {
        "train": source["available_at_ts"].dt.date.between(
            max(registry.period_start, split.train_start), split.train_end
        ),
        "validation": source["available_at_ts"].dt.date.between(
            split.validation_start, split.validation_end
        ),
        "test": source["available_at_ts"].dt.date.between(
            split.test_start, min(registry.period_end, split.test_end)
        ),
    }
    for name, mask in masks.items():
        result[name] = float(source.loc[mask, source_column].notna().mean()) if mask.any() else 0.0
    scoped = masks["train"] | masks["validation"] | masks["test"]
    total = float(source.loc[scoped, source_column].notna().mean()) if scoped.any() else 0.0
    return total, result


def _quality_entries(
    observations: pd.DataFrame,
    bundle: CertifiedSecBundle,
    registry: FundamentalsRegistry,
    split: ChronologicalSplitConfig,
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for company in registry.companies:
        for feature in registry.features:
            group = observations.loc[
                (observations["ticker"] == company.ticker)
                & (observations["cik"] == company.cik)
                & (observations["feature_id"] == feature.feature_id)
            ].copy()
            split_rows = {
                name: int((group["split"] == name).sum())
                for name in ("train", "validation", "test")
            }
            coverage_total, coverage_split = _source_coverage(
                bundle,
                registry,
                split,
                company.ticker,
                company.cik,
                feature.source_column,
            )
            periods = pd.DatetimeIndex(
                group["period_end"].drop_duplicates().sort_values()
            )
            if len(periods):
                gaps = len(
                    _expected_quarters(periods.min(), periods.max()).difference(
                        periods.to_period("Q")
                    )
                )
                first_period = group["period_end"].min().date().isoformat()
                last_period = group["period_end"].max().date().isoformat()
                first_available = group["available_at_ts"].min().isoformat()
                last_available = group["available_at_ts"].max().isoformat()
                units = sorted(group["unit"].dropna().unique().tolist())
                nulls = int(group["value"].isna().sum())
                unreliable = int((~group["is_reliable"]).sum())
                amendments = int(group["is_amendment"].sum())
                restatements = int(group["is_restatement"].sum())
                negatives = int((group["value"] < 0).sum())
                duplicates = int(group.duplicated(list(LOGICAL_KEY)).sum())
                content_hash = _frame_hash(group)
            else:
                gaps = len(
                    pd.period_range(
                        registry.period_start,
                        registry.period_end,
                        freq="Q",
                    )
                )
                first_period = None
                last_period = None
                first_available = None
                last_available = None
                units = []
                nulls = 0
                unreliable = 0
                amendments = 0
                restatements = 0
                negatives = 0
                duplicates = 0
                content_hash = _canonical_hash([])
            entries.append(
                {
                    "ticker": company.ticker,
                    "cik": company.cik,
                    "sector": company.sector,
                    "feature_id": feature.feature_id,
                    "source_column": feature.source_column,
                    "rows": len(group),
                    "rows_by_split": split_rows,
                    "coverage_total": coverage_total,
                    "coverage_by_split": coverage_split,
                    "first_period_end": first_period,
                    "last_period_end": last_period,
                    "first_available_at_ts": first_available,
                    "last_available_at_ts": last_available,
                    "nulls": nulls,
                    "unreliable": unreliable,
                    "amendments": amendments,
                    "restatements": restatements,
                    "units": units,
                    "negative_values": negatives,
                    "logical_key_duplicates": duplicates,
                    "gaps": gaps,
                    "sha256": content_hash,
                    "lineage": {
                        "source_asset": "model_interface",
                        "feature_lineage_field": "quarterly_feature_lineage_json",
                        "source_hash": registry.source.interface_sha256,
                    },
                }
            )
    return entries


def _git_ignores(path: Path) -> bool:
    try:
        path.relative_to(PROJECT_ROOT)
    except ValueError:
        return True
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", str(path)],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


def _write_bundle(
    *,
    output_dir: Path,
    bundle_dir: Path,
    registry_path: Path,
) -> None:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    for filename in OUTPUT_FILENAMES:
        shutil.copy2(output_dir / filename, bundle_dir / filename)
    shutil.copy2(registry_path, bundle_dir / "fundamentals_pilot.yaml")
    readme = """# Fundamentals pilot bundle

Private, local handoff bundle for the common B5-T1 base.

- Validate every file against `SHA256SUMS.txt`.
- Keep the two Parquet files, quality report and execution manifest out of Git.
- After the Phase 4 PR is merged, distribute through a private GitHub Release
  or approved shared storage.
- Do not include the SEC cache, DuckDB database or upstream extraction pipeline.
- Data remains at native filing-event frequency; no daily panel is included.
"""
    (bundle_dir / "README.md").write_text(readme, encoding="utf-8")
    hash_files = [
        *OUTPUT_FILENAMES,
        "fundamentals_pilot.yaml",
        "README.md",
    ]
    hashes = [
        f"{_file_sha256(bundle_dir / filename)}  {filename}" for filename in hash_files
    ]
    (bundle_dir / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="utf-8")


def build_fundamentals_pilot_artifacts(
    *,
    bundle: CertifiedSecBundle,
    registry: FundamentalsRegistry,
    split_config: ChronologicalSplitConfig,
    output_dir: Path,
    sample_path: Path,
    bundle_dir: Path,
    registry_path: Path,
    contract_version: str,
    project_config_hash: str,
) -> FundamentalsBuildResult:
    """Build, certify and persist only the approved native filing-event artifacts."""

    expected_hashes = {
        "model_interface": registry.source.interface_sha256,
        "model_feature_contract": registry.source.feature_contract_sha256,
    }
    for name, expected in expected_hashes.items():
        actual = bundle.fingerprints[name].sha256
        if actual != expected:
            raise FundamentalsBuildError(
                f"{name} hash differs from the frozen registry contract"
            )
    source_before = fingerprint_sec_assets(bundle.paths)
    observations, repeated_states = _build_long_observations(
        bundle, registry, split_config
    )
    company_split_rows = (
        observations.groupby(["ticker", "cik", "split"], dropna=False)
        .size()
        .unstack(fill_value=0)
    )
    for company in registry.companies:
        counts = company_split_rows.loc[(company.ticker, company.cik)]
        missing_splits = [
            name for name in ("train", "validation", "test") if int(counts.get(name, 0)) == 0
        ]
        if missing_splits:
            raise FundamentalsBuildError(
                f"{company.ticker}/{company.cik}: no usable company observations in "
                f"{', '.join(missing_splits)}"
            )
    quality_entries = _quality_entries(
        observations, bundle, registry, split_config
    )
    datasets = {
        "fundamentals_energy_native.parquet": observations.loc[
            observations["sector"] == "Energy"
        ].reset_index(drop=True),
        "fundamentals_utilities_native.parquet": observations.loc[
            observations["sector"] == "Utilities"
        ].reset_index(drop=True),
    }
    if any(frame.empty for frame in datasets.values()):
        raise FundamentalsBuildError("both sector datasets must be non-empty")

    run_identity = {
        "contract_version": contract_version,
        "registry_hash": fundamentals_registry_hash(registry),
        "source_hashes": expected_hashes,
        "split": split_config.model_dump(mode="json"),
    }
    run_id = f"fundamentals-pilot-{_canonical_hash(run_identity)[:16]}"
    quality: dict[str, Any] = {
        "schema_version": "1.0",
        "status": "CERTIFIED",
        "run_id": run_id,
        "contract_version": contract_version,
        "registry_version": registry.registry_version,
        "registry_hash": fundamentals_registry_hash(registry),
        "period_start": registry.period_start.isoformat(),
        "period_end": registry.period_end.isoformat(),
        "summary": {
            "companies": int(observations[["ticker", "cik"]].drop_duplicates().shape[0]),
            "features": int(observations["feature_id"].nunique()),
            "Energy": int(
                observations.loc[observations["sector"] == "Energy", ["ticker", "cik"]]
                .drop_duplicates()
                .shape[0]
            ),
            "Utilities": int(
                observations.loc[observations["sector"] == "Utilities", ["ticker", "cik"]]
                .drop_duplicates()
                .shape[0]
            ),
            "rows": len(observations),
            "repeated_state_rows_collapsed": repeated_states,
            "amendments": int(observations["is_amendment"].sum()),
            "restatements": int(observations["is_restatement"].sum()),
            "nulls": int(observations["value"].isna().sum()),
            "unreliable": int((~observations["is_reliable"]).sum()),
        },
        "invariants": {
            "exactly_12_companies": observations[["ticker", "cik"]].drop_duplicates().shape[0]
            == 12,
            "exactly_10_features": observations["feature_id"].nunique() == 10,
            "sector_distribution_6_6": all(
                frame[["ticker", "cik"]].drop_duplicates().shape[0] == 6
                for frame in datasets.values()
            ),
            "allowlisted_features_only": True,
            "cutoff_applied": True,
            "cik_is_text": str(observations["cik"].dtype) == "string",
            "timestamps_are_utc": str(observations["available_at_ts"].dtype)
            == "datetime64[ns, UTC]",
            "logical_key_duplicates": int(
                observations.duplicated(list(LOGICAL_KEY)).sum()
            ),
            "groups_are_separate": not (
                set(datasets["fundamentals_energy_native.parquet"]["ticker"])
                & set(datasets["fundamentals_utilities_native.parquet"]["ticker"])
            ),
            "imputed_rows": int(observations["is_imputed"].sum()),
            "interpolated_rows": int(observations["is_interpolated"].sum()),
            "daily_rows": int((observations["native_frequency"] == "daily").sum()),
            "asof_panel_built": False,
            "source_unchanged": False,
            "outputs_ignored_by_git": all(
                _git_ignores(output_dir / filename) for filename in OUTPUT_FILENAMES
            ),
        },
        "company_feature_quality": quality_entries,
    }
    boolean_gates = (
        "exactly_12_companies",
        "exactly_10_features",
        "sector_distribution_6_6",
        "allowlisted_features_only",
        "cutoff_applied",
        "cik_is_text",
        "timestamps_are_utc",
        "groups_are_separate",
        "outputs_ignored_by_git",
    )
    if not all(quality["invariants"][name] for name in boolean_gates):
        raise FundamentalsBuildError("one or more mandatory fundamentals quality gates failed")
    for zero_gate in (
        "logical_key_duplicates",
        "imputed_rows",
        "interpolated_rows",
        "daily_rows",
    ):
        if quality["invariants"][zero_gate] != 0:
            raise FundamentalsBuildError(f"mandatory zero gate failed: {zero_gate}")

    output_dir.mkdir(parents=True, exist_ok=True)
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(
            prefix=".fundamentals-native-", dir=output_dir
        ) as temporary:
            temporary_dir = Path(temporary)
            files: dict[str, Any] = {}
            for filename, frame in datasets.items():
                path = temporary_dir / filename
                frame.to_parquet(path, index=False, engine="pyarrow")
                files[filename] = {
                    "path": filename,
                    "rows": len(frame),
                    "columns": len(frame.columns),
                    "sha256": _file_sha256(path),
                    "companies": sorted(frame["ticker"].unique().tolist()),
                    "features": sorted(frame["feature_id"].unique().tolist()),
                }
            quality["invariants"]["source_unchanged"] = (
                fingerprint_sec_assets(bundle.paths) == source_before
            )
            if not quality["invariants"]["source_unchanged"]:
                raise FundamentalsBuildError("certified SEC sources changed during export")
            quality_path = temporary_dir / "fundamentals_native_quality.json"
            quality_path.write_text(
                json.dumps(quality, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            files[quality_path.name] = {
                "path": quality_path.name,
                "sha256": _file_sha256(quality_path),
            }
            manifest: dict[str, Any] = {
                "schema_version": "1.0",
                "status": "CERTIFIED",
                "run_id": run_id,
                "contract_version": contract_version,
                "project_config_hash": project_config_hash,
                "registry_version": registry.registry_version,
                "registry_hash": fundamentals_registry_hash(registry),
                "source": {
                    "name": registry.source.source_name,
                    "access_mode": "read_only",
                    "assets": {
                        name: {
                            "sha256": fingerprint.sha256,
                            "size_bytes": fingerprint.size_bytes,
                        }
                        for name, fingerprint in sorted(source_before.items())
                    },
                },
                "period_start": registry.period_start.isoformat(),
                "period_end": registry.period_end.isoformat(),
                "missing_policy": registry.missing_policy.model_dump(mode="json"),
                "restatement_policy": registry.restatement_policy.model_dump(mode="json"),
                "files": {
                    **files,
                    "fundamentals_native_manifest.json": {
                        "path": "fundamentals_native_manifest.json"
                    },
                },
            }
            manifest_path = temporary_dir / "fundamentals_native_manifest.json"
            manifest_path.write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            for filename in OUTPUT_FILENAMES:
                os.replace(temporary_dir / filename, output_dir / filename)
    except (OSError, ImportError, ValueError) as exc:
        raise FundamentalsBuildError(
            f"cannot write native fundamentals artifacts: {exc}"
        ) from exc

    sample = (
        observations.loc[observations["is_initial_publication"]]
        .sort_values(["sector", "ticker", "feature_id", "period_end"], kind="stable")
        .groupby(["ticker", "cik", "feature_id"], sort=False, as_index=False)
        .tail(1)
        .sort_values(["sector", "ticker", "feature_id"], kind="stable")
    )
    sample_columns = [
        "ticker",
        "cik",
        "sector",
        "feature_id",
        "value",
        "unit",
        "feature_type",
        "period_start",
        "period_end",
        "available_at_ts",
        "form",
        "version_number",
        "is_initial_publication",
        "is_amendment",
        "is_restatement",
        "is_reliable",
        "availability_precision",
        "source",
    ]
    sample = sample[sample_columns].reset_index(drop=True)
    sample.to_csv(sample_path, index=False, lineterminator="\n")
    _write_bundle(
        output_dir=output_dir,
        bundle_dir=bundle_dir,
        registry_path=registry_path,
    )
    return FundamentalsBuildResult(
        observations=observations,
        native_datasets=datasets,
        quality=quality,
        manifest=manifest,
        sample=sample,
        bundle_dir=bundle_dir,
    )
