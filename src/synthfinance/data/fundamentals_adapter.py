"""Strict read-only access to the certified SEC fundamental interface."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SEC_CONFIG = PROJECT_ROOT / "configs" / "data_sources" / "sec_fundamentals.yaml"

_EXPLICIT_PATH_ENV = {
    "model_interface": "SEC_MODEL_INTERFACE_PATH",
    "model_feature_contract": "SEC_MODEL_CONTRACT_PATH",
    "eligible_universe": "SEC_ELIGIBLE_UNIVERSE_PATH",
    "membership_pit": "SEC_MEMBERSHIP_PIT_PATH",
    "model_quality": "SEC_MODEL_QUALITY_PATH",
    "final_certification": "SEC_CERTIFICATION_PATH",
}


class FundamentalsSourceError(RuntimeError):
    """Raised when the configured certified SEC interface cannot be used."""


@dataclass(frozen=True)
class FileFingerprint:
    """Read-only file identity used to detect accidental source mutation."""

    size_bytes: int
    modified_ns: int
    sha256: str


@dataclass(frozen=True)
class SecSourcePaths:
    """The seven configured SEC locations: root plus six required assets."""

    root: Path
    model_interface: Path
    model_feature_contract: Path
    eligible_universe: Path
    membership_pit: Path
    model_quality: Path
    final_certification: Path

    def assets(self) -> dict[str, Path]:
        """Return only the six authoritative Parquet/JSON assets."""

        return {
            name: getattr(self, name)
            for name in (
                "model_interface",
                "model_feature_contract",
                "eligible_universe",
                "membership_pit",
                "model_quality",
                "final_certification",
            )
        }


@dataclass(frozen=True)
class CertifiedSecBundle:
    """Validated in-memory views of the six authoritative SEC artifacts."""

    paths: SecSourcePaths
    interface: pd.DataFrame
    feature_contract: dict[str, Any]
    eligible_universe: pd.DataFrame
    membership_pit: pd.DataFrame
    model_quality: dict[str, Any]
    final_certification: dict[str, Any]
    fingerprints: dict[str, FileFingerprint]


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise FundamentalsSourceError(f"cannot read SEC configuration {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise FundamentalsSourceError("SEC configuration root must be a mapping")
    return payload


def _configured_environment(
    environment: Mapping[str, str] | None,
    dotenv_path: Path | None,
) -> dict[str, str]:
    dotenv_values_map: dict[str, str] = {}
    selected_dotenv = dotenv_path if dotenv_path is not None else PROJECT_ROOT / ".env"
    if selected_dotenv.is_file():
        dotenv_values_map = {
            key: value for key, value in dotenv_values(selected_dotenv).items() if value is not None
        }
    process_environment = dict(os.environ if environment is None else environment)
    return {**dotenv_values_map, **process_environment}


def _required_value(environment: Mapping[str, str], key: str) -> str:
    value = environment.get(key, "").strip()
    if not value:
        raise FundamentalsSourceError(f"{key} is not configured")
    return value


def resolve_sec_source_paths(
    config_path: Path = DEFAULT_SEC_CONFIG,
    *,
    environment: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> SecSourcePaths:
    """Resolve exact configured paths without directory scans or fallbacks."""

    config = _read_yaml(config_path.resolve())
    if config.get("access_mode") != "read_only":
        raise FundamentalsSourceError("SEC source configuration must declare access_mode=read_only")
    configured = _configured_environment(environment, dotenv_path)
    root_env = str(config["root_env"])
    scope_env = str(config["scope_env"])
    pit_scope_env = str(config["pit_scope_env"])
    root = Path(_required_value(configured, root_env)).expanduser().resolve()
    scope = configured.get(scope_env, str(config["defaults"]["scope"])).strip()
    pit_scope = configured.get(pit_scope_env, str(config["defaults"]["pit_scope"])).strip()
    if not scope or not pit_scope:
        raise FundamentalsSourceError("SEC scope and PIT scope must be configured")

    resolved: dict[str, Path] = {}
    for name, env_name in _EXPLICIT_PATH_ENV.items():
        spec = config["required_assets"][name]
        derived = (
            root / str(spec["relative_path"]).format(scope=scope, pit_scope=pit_scope)
        ).resolve()
        explicit = Path(_required_value(configured, env_name)).expanduser().resolve()
        if explicit != derived:
            raise FundamentalsSourceError(
                f"{env_name} does not match the canonical path derived from {root_env}"
            )
        if not explicit.is_file():
            raise FundamentalsSourceError(f"configured SEC asset does not exist: {env_name}")
        resolved[name] = explicit
    return SecSourcePaths(root=root, **resolved)


def _fingerprint(path: Path) -> FileFingerprint:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        stat = path.stat()
    except OSError as exc:
        raise FundamentalsSourceError(f"cannot fingerprint configured SEC asset: {path}") from exc
    return FileFingerprint(
        size_bytes=stat.st_size,
        modified_ns=stat.st_mtime_ns,
        sha256=digest.hexdigest(),
    )


def fingerprint_sec_assets(paths: SecSourcePaths) -> dict[str, FileFingerprint]:
    """Fingerprint only the six configured assets without modifying them."""

    return {name: _fingerprint(path) for name, path in paths.assets().items()}


def _load_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise FundamentalsSourceError(f"cannot parse configured SEC JSON: {path}") from exc
    if not isinstance(payload, dict):
        raise FundamentalsSourceError(f"configured SEC JSON must contain an object: {path}")
    return payload


def _load_parquet(path: Path) -> pd.DataFrame:
    try:
        return pd.read_parquet(path, engine="pyarrow")
    except (OSError, ImportError, ValueError) as exc:
        raise FundamentalsSourceError(f"cannot read configured SEC Parquet: {path}") from exc


def _quality_error_count(payload: Mapping[str, Any]) -> int:
    value = payload.get("n_errors")
    if value is not None:
        return int(value)
    errors = payload.get("errors", [])
    return len(errors) if isinstance(errors, list) else 0


def validate_certified_sec_source(
    paths: SecSourcePaths,
    config_path: Path = DEFAULT_SEC_CONFIG,
) -> CertifiedSecBundle:
    """Load and certify the six assets while proving that none changed."""

    config = _read_yaml(config_path.resolve())
    before = fingerprint_sec_assets(paths)
    interface = _load_parquet(paths.model_interface)
    feature_contract = _load_json(paths.model_feature_contract)
    eligible_universe = _load_parquet(paths.eligible_universe)
    membership_pit = _load_parquet(paths.membership_pit)
    model_quality = _load_json(paths.model_quality)
    final_certification = _load_json(paths.final_certification)
    after = fingerprint_sec_assets(paths)
    if before != after:
        raise FundamentalsSourceError(
            "a certified SEC source asset changed during read-only access"
        )

    interface_spec = config["required_assets"]["model_interface"]
    expected_shape = (
        int(interface_spec["expected_rows"]),
        int(interface_spec["expected_columns"]),
    )
    if interface.shape != expected_shape:
        raise FundamentalsSourceError(
            f"model interface shape mismatch: expected {expected_shape}, got {interface.shape}"
        )
    allowlist = feature_contract.get("trainable_feature_columns")
    expected_features = int(
        config["required_assets"]["model_feature_contract"]["expected_trainable_features"]
    )
    if not isinstance(allowlist, list) or len(allowlist) != expected_features:
        raise FundamentalsSourceError(
            f"feature allowlist mismatch: expected {expected_features} entries"
        )
    if len(allowlist) != len(set(allowlist)) or not set(allowlist).issubset(interface.columns):
        raise FundamentalsSourceError(
            "feature allowlist is duplicated or absent from the interface"
        )

    expected_quality = config["required_assets"]["model_quality"]
    if model_quality.get("model_readiness") != expected_quality["expected_status"]:
        raise FundamentalsSourceError("model interface readiness does not match its contract")
    if _quality_error_count(model_quality) != int(expected_quality["expected_errors"]):
        raise FundamentalsSourceError("model interface quality report contains errors")
    expected_certification = config["required_assets"]["final_certification"]["expected_status"]
    if final_certification.get("status") != expected_certification:
        raise FundamentalsSourceError("final SEC certification does not match its contract")
    if interface["ticker"].nunique(dropna=True) != 70:
        raise FundamentalsSourceError("certified interface must contain 70 tickers")
    if interface["cik"].astype("string").nunique(dropna=True) != 73:
        raise FundamentalsSourceError("certified interface must contain 73 CIK")

    interface = interface.copy()
    interface["cik"] = interface["cik"].astype("string")
    interface["available_at_ts"] = pd.to_datetime(interface["available_at_ts"], utc=True)
    eligible_universe = eligible_universe.copy()
    eligible_universe["cik"] = eligible_universe["cik"].astype("string")
    membership_pit = membership_pit.copy()
    membership_pit["cik"] = membership_pit["cik"].astype("string")
    return CertifiedSecBundle(
        paths=paths,
        interface=interface,
        feature_contract=feature_contract,
        eligible_universe=eligible_universe,
        membership_pit=membership_pit,
        model_quality=model_quality,
        final_certification=final_certification,
        fingerprints=before,
    )
