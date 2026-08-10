"""Configuration precedence and validation tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from synthfinance.settings import load_settings, settings_hash


def test_precedence_cli_over_env_over_yaml(minimal_config: Path, tmp_path: Path) -> None:
    settings = load_settings(
        minimal_config,
        environment={"SYNTHFINANCE_SEED": "13"},
        cli_overrides={"seed": 21},
        dotenv_path=tmp_path / "absent.env",
    )

    assert settings.seed == 21
    assert settings.project_name == "test-synthfinance"


def test_environment_overrides_yaml(minimal_config: Path, tmp_path: Path) -> None:
    settings = load_settings(
        minimal_config,
        environment={
            "SYNTHFINANCE_SEED": "13",
            "SEC_FUNDAMENTALS_ROOT": str(tmp_path),
        },
        dotenv_path=tmp_path / "absent.env",
    )

    assert settings.seed == 13
    assert settings.paths.sec_fundamentals_root == tmp_path


def test_dotenv_overrides_yaml(minimal_config: Path, tmp_path: Path) -> None:
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text("SYNTHFINANCE_SEED=9\n", encoding="utf-8")

    settings = load_settings(
        minimal_config,
        environment={},
        dotenv_path=dotenv_path,
    )

    assert settings.seed == 9


def test_blank_environment_values_do_not_override_yaml(
    minimal_config: Path,
    tmp_path: Path,
) -> None:
    settings = load_settings(
        minimal_config,
        environment={"SYNTHFINANCE_SEED": "", "SEC_FUNDAMENTALS_ROOT": ""},
        dotenv_path=tmp_path / "absent.env",
    )

    assert settings.seed == 7
    assert settings.paths.sec_fundamentals_root is None


def test_invalid_timezone_is_rejected(minimal_config: Path, tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="unknown IANA timezone"):
        load_settings(
            minimal_config,
            environment={"SYNTHFINANCE_TIMEZONE": "Mars/Olympus_Mons"},
            dotenv_path=tmp_path / "absent.env",
        )


def test_common_calendars_cannot_be_redefined(
    minimal_config: Path,
    tmp_path: Path,
) -> None:
    text = minimal_config.read_text(encoding="utf-8").replace(
        "calendar_market: NYSE",
        "calendar_market: federal_business_day",
    )
    minimal_config.write_text(text, encoding="utf-8")

    with pytest.raises(ValidationError, match="calendar_market"):
        load_settings(
            minimal_config,
            environment={},
            dotenv_path=tmp_path / "absent.env",
        )


def test_config_hash_is_stable(minimal_config: Path, tmp_path: Path) -> None:
    kwargs = {
        "config_path": minimal_config,
        "environment": {},
        "dotenv_path": tmp_path / "absent.env",
    }
    first = load_settings(**kwargs)
    second = load_settings(**kwargs)

    assert settings_hash(first) == settings_hash(second)
    assert len(settings_hash(first)) == 64
