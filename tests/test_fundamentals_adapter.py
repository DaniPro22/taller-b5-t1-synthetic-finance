"""Strict path and read-only certification tests for the SEC adapter."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from synthfinance.data.fundamentals_adapter import (
    FundamentalsSourceError,
    resolve_sec_source_paths,
    validate_certified_sec_source,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _certified_fixture(tmp_path: Path) -> tuple[Path, dict[str, str], dict[str, Path]]:
    root = tmp_path / "certified"
    scope = "fixture_scope"
    pit_scope = "fixture_pit_scope"
    specs = {
        "model_interface": f"data/processed/{scope}/model_interface/interface.parquet",
        "model_feature_contract": f"data/processed/{scope}/model_interface/contract.json",
        "eligible_universe": f"data/interim/{scope}/universe/eligible.parquet",
        "membership_pit": f"data/interim/{pit_scope}/universe/membership.parquet",
        "model_quality": f"data/processed/{scope}/quality/model_quality.json",
        "final_certification": f"data/processed/{scope}/quality/certification.json",
    }
    paths = {name: root / relative for name, relative in specs.items()}
    for path in paths.values():
        path.parent.mkdir(parents=True, exist_ok=True)

    features = [f"feature_{index:02d}" for index in range(95)]
    rows: list[dict[str, object]] = []
    for index in range(73):
        row: dict[str, object] = {
            "ticker": f"T{index % 70:02d}",
            "cik": f"{index + 1:010d}",
            "available_at_ts": pd.Timestamp("2018-01-01", tz="UTC"),
        }
        row.update({feature: float(index) for feature in features})
        row.update({f"filler_{number:02d}": number for number in range(39)})
        rows.append(row)
    interface = pd.DataFrame(rows)
    assert interface.shape == (73, 137)
    interface.to_parquet(paths["model_interface"], index=False)
    paths["model_feature_contract"].write_text(
        json.dumps({"trainable_feature_columns": features}),
        encoding="utf-8",
    )
    pd.DataFrame(
        {"ticker": ["T00"], "cik": ["0000000001"], "is_model_eligible": [True]}
    ).to_parquet(paths["eligible_universe"], index=False)
    pd.DataFrame(
        {
            "ticker": ["T00"],
            "cik": ["0000000001"],
            "valid_from": [pd.Timestamp("2010-01-01")],
            "valid_to": [pd.NaT],
        }
    ).to_parquet(paths["membership_pit"], index=False)
    paths["model_quality"].write_text(
        json.dumps(
            {
                "status": "PASS_WITH_WARNINGS",
                "model_readiness": "ELIGIBLE_WITH_WARNINGS",
                "n_errors": 0,
            }
        ),
        encoding="utf-8",
    )
    paths["final_certification"].write_text(
        json.dumps({"status": "CERTIFIED", "blocking_failures": []}),
        encoding="utf-8",
    )
    config = {
        "access_mode": "read_only",
        "root_env": "SEC_FUNDAMENTALS_ROOT",
        "scope_env": "SEC_SCOPE",
        "pit_scope_env": "SEC_PIT_SCOPE",
        "defaults": {"scope": scope, "pit_scope": pit_scope},
        "required_assets": {
            "model_interface": {
                "relative_path": specs["model_interface"],
                "expected_rows": 73,
                "expected_columns": 137,
            },
            "model_feature_contract": {
                "relative_path": specs["model_feature_contract"],
                "expected_trainable_features": 95,
            },
            "eligible_universe": {"relative_path": specs["eligible_universe"]},
            "membership_pit": {"relative_path": specs["membership_pit"]},
            "model_quality": {
                "relative_path": specs["model_quality"],
                "expected_status": "ELIGIBLE_WITH_WARNINGS",
                "expected_errors": 0,
            },
            "final_certification": {
                "relative_path": specs["final_certification"],
                "expected_status": "CERTIFIED",
            },
        },
    }
    config_path = tmp_path / "sec.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    environment = {
        "SEC_FUNDAMENTALS_ROOT": str(root),
        "SEC_SCOPE": scope,
        "SEC_PIT_SCOPE": pit_scope,
        "SEC_MODEL_INTERFACE_PATH": str(paths["model_interface"]),
        "SEC_MODEL_CONTRACT_PATH": str(paths["model_feature_contract"]),
        "SEC_ELIGIBLE_UNIVERSE_PATH": str(paths["eligible_universe"]),
        "SEC_MEMBERSHIP_PIT_PATH": str(paths["membership_pit"]),
        "SEC_MODEL_QUALITY_PATH": str(paths["model_quality"]),
        "SEC_CERTIFICATION_PATH": str(paths["final_certification"]),
    }
    return config_path, environment, paths


def test_adapter_resolves_only_exact_configured_paths(tmp_path: Path) -> None:
    config_path, environment, expected = _certified_fixture(tmp_path)

    paths = resolve_sec_source_paths(config_path, environment=environment)

    assert paths.assets() == {name: path.resolve() for name, path in expected.items()}
    wrong = dict(environment)
    wrong["SEC_MODEL_INTERFACE_PATH"] = str(tmp_path / "other.parquet")
    with pytest.raises(FundamentalsSourceError, match="does not match"):
        resolve_sec_source_paths(config_path, environment=wrong)


def test_certification_is_read_only_and_preserves_cik_and_utc(tmp_path: Path) -> None:
    config_path, environment, expected = _certified_fixture(tmp_path)
    paths = resolve_sec_source_paths(config_path, environment=environment)
    before = {
        name: (path.stat().st_mtime_ns, _sha256(path)) for name, path in expected.items()
    }

    bundle = validate_certified_sec_source(paths, config_path)

    after = {
        name: (path.stat().st_mtime_ns, _sha256(path)) for name, path in expected.items()
    }
    assert before == after
    assert str(bundle.interface["cik"].dtype) == "string"
    assert str(bundle.interface["available_at_ts"].dtype) == "datetime64[ns, UTC]"
    assert bundle.model_quality["model_readiness"] == "ELIGIBLE_WITH_WARNINGS"
    assert bundle.final_certification["status"] == "CERTIFIED"
