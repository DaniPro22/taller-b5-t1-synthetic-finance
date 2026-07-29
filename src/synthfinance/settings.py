"""Validated project settings with explicit and auditable precedence."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, field_validator

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "project.yaml"


class SettingsLoadError(RuntimeError):
    """Raised when configuration cannot be loaded before Pydantic validation."""


class PathSettings(BaseModel):
    """Local paths. Every field is optional until its pipeline stage is used."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    project_data_root: Path | None = None
    artifact_root: Path | None = None
    sec_fundamentals_root: Path | None = None
    sec_model_interface_path: Path | None = None
    sec_model_contract_path: Path | None = None
    sec_eligible_universe_path: Path | None = None
    sec_membership_pit_path: Path | None = None
    sec_model_quality_path: Path | None = None
    sec_certification_path: Path | None = None
    sec_duckdb_path: Path | None = None

    @field_validator("*", mode="before")
    @classmethod
    def blank_paths_are_unset(cls, value: object) -> object:
        """Treat blank environment variables as an intentionally unset path."""

        if isinstance(value, str):
            value = value.strip()
            if not value:
                return None
            return Path(os.path.expandvars(value)).expanduser()
        return value


class ProjectSettings(BaseModel):
    """Common settings that model branches may consume but not redefine."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    project_name: str = "taller-b5-t1-synthetic-finance"
    contract_version: str = "0.1.0"
    seed: int = 42
    timezone: str = "America/New_York"
    storage_timezone: Literal["UTC"] = "UTC"
    calendar_daily: Literal["calendar_day"] = "calendar_day"
    calendar_market: Literal["NYSE"] = "NYSE"
    float_dtype: Literal["float32", "float64"] = "float32"
    fail_on_pit_violation: bool = True
    fail_on_schema_violation: bool = True
    sec_scope: str = "energy_utilities_sec_fmp_validation_2000_2026"
    sec_pit_scope: str = "sp500_energy_utilities_pit_2000"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    json_logs: bool = False
    paths: PathSettings = PathSettings()

    @field_validator("timezone", "storage_timezone")
    @classmethod
    def timezone_must_exist(cls, value: str) -> str:
        """Reject timezone names that cannot be resolved on the host."""

        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"unknown IANA timezone: {value}") from exc
        return value

    @field_validator("seed")
    @classmethod
    def seed_must_be_non_negative(cls, value: int) -> int:
        """Keep official seeds portable across random-number libraries."""

        if value < 0:
            raise ValueError("seed must be non-negative")
        return value


_ENVIRONMENT_FIELDS: dict[str, tuple[str, ...]] = {
    "SYNTHFINANCE_PROJECT_NAME": ("project_name",),
    "SYNTHFINANCE_CONTRACT_VERSION": ("contract_version",),
    "SYNTHFINANCE_SEED": ("seed",),
    "SYNTHFINANCE_TIMEZONE": ("timezone",),
    "SYNTHFINANCE_STORAGE_TIMEZONE": ("storage_timezone",),
    "SYNTHFINANCE_LOG_LEVEL": ("log_level",),
    "SYNTHFINANCE_JSON_LOGS": ("json_logs",),
    "PROJECT_DATA_ROOT": ("paths", "project_data_root"),
    "ARTIFACT_ROOT": ("paths", "artifact_root"),
    "SEC_FUNDAMENTALS_ROOT": ("paths", "sec_fundamentals_root"),
    "SEC_MODEL_INTERFACE_PATH": ("paths", "sec_model_interface_path"),
    "SEC_MODEL_CONTRACT_PATH": ("paths", "sec_model_contract_path"),
    "SEC_ELIGIBLE_UNIVERSE_PATH": ("paths", "sec_eligible_universe_path"),
    "SEC_MEMBERSHIP_PIT_PATH": ("paths", "sec_membership_pit_path"),
    "SEC_MODEL_QUALITY_PATH": ("paths", "sec_model_quality_path"),
    "SEC_CERTIFICATION_PATH": ("paths", "sec_certification_path"),
    "SEC_DUCKDB_PATH": ("paths", "sec_duckdb_path"),
    "SEC_SCOPE": ("sec_scope",),
    "SEC_PIT_SCOPE": ("sec_pit_scope",),
}


def _deep_merge(base: dict[str, Any], overlay: Mapping[str, Any]) -> dict[str, Any]:
    """Recursively merge mappings without mutating either input."""

    merged = dict(base)
    for key, value in overlay.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), Mapping):
            merged[key] = _deep_merge(dict(merged[key]), value)
        else:
            merged[key] = value
    return merged


def _set_nested(target: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    cursor = target
    for key in path[:-1]:
        cursor = cursor.setdefault(key, {})
    cursor[path[-1]] = value


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise SettingsLoadError(f"configuration file does not exist: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise SettingsLoadError(f"cannot read configuration {path}: {exc}") from exc
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise SettingsLoadError(f"configuration root must be a mapping: {path}")
    return raw


def _environment_overlay(environment: Mapping[str, str]) -> dict[str, Any]:
    overlay: dict[str, Any] = {}
    for env_name, field_path in _ENVIRONMENT_FIELDS.items():
        if env_name in environment and environment[env_name].strip():
            _set_nested(overlay, field_path, environment[env_name])
    return overlay


def load_settings(
    config_path: Path | None = None,
    *,
    cli_overrides: Mapping[str, Any] | None = None,
    environment: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> ProjectSettings:
    """Load settings with CLI > process env > .env > YAML > safe defaults."""

    selected_config = (config_path or DEFAULT_CONFIG_PATH).resolve()
    project_root = selected_config.parent.parent
    selected_dotenv = dotenv_path if dotenv_path is not None else project_root / ".env"

    dotenv_environment: dict[str, str] = {}
    if selected_dotenv.is_file():
        dotenv_environment = {
            key: value for key, value in dotenv_values(selected_dotenv).items() if value is not None
        }

    process_environment = dict(os.environ if environment is None else environment)
    combined_environment = {**dotenv_environment, **process_environment}

    resolved = ProjectSettings().model_dump(mode="python")
    resolved = _deep_merge(resolved, _read_yaml(selected_config))
    resolved = _deep_merge(resolved, _environment_overlay(combined_environment))
    if cli_overrides:
        resolved = _deep_merge(resolved, cli_overrides)
    return ProjectSettings.model_validate(resolved)


def settings_as_dict(settings: ProjectSettings) -> dict[str, Any]:
    """Return a JSON-compatible representation for CLI output and hashing."""

    return settings.model_dump(mode="json")


def settings_hash(settings: ProjectSettings) -> str:
    """Hash the resolved contract deterministically without writing a manifest."""

    canonical = json.dumps(
        settings_as_dict(settings),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
