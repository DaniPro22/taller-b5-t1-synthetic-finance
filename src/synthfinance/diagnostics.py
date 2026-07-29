"""Read-only environment diagnostics used by the ``doctor`` command."""

from __future__ import annotations

import importlib.metadata
import os
import platform
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from synthfinance.settings import PROJECT_ROOT, ProjectSettings

CheckStatus = Literal["pass", "warn", "fail"]


@dataclass(frozen=True)
class DiagnosticCheck:
    """One auditable check with no filesystem mutation."""

    name: str
    status: CheckStatus
    detail: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class DoctorReport:
    """Aggregate diagnostics and provide a stable CLI payload."""

    checks: tuple[DiagnosticCheck, ...]

    @property
    def errors(self) -> int:
        return sum(check.status == "fail" for check in self.checks)

    @property
    def warnings(self) -> int:
        return sum(check.status == "warn" for check in self.checks)

    @property
    def status(self) -> CheckStatus:
        if self.errors:
            return "fail"
        if self.warnings:
            return "warn"
        return "pass"

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "errors": self.errors,
            "warnings": self.warnings,
            "checks": [check.to_dict() for check in self.checks],
        }


def _python_check() -> DiagnosticCheck:
    required = (3, 11)
    current = sys.version_info[:2]
    status: CheckStatus = "pass" if current == required else "fail"
    detail = f"{platform.python_version()} (required: 3.11.x)"
    return DiagnosticCheck("python", status, detail)


def _dependency_checks() -> list[DiagnosticCheck]:
    required = (
        "exchange-calendars",
        "pandas",
        "pyarrow",
        "pydantic",
        "python-dotenv",
        "PyYAML",
        "typer",
        "tzdata",
    )
    optional = (
        "duckdb",
        "matplotlib",
        "numpy",
        "scikit-learn",
        "torch",
    )
    checks: list[DiagnosticCheck] = []
    for distribution in required:
        try:
            version = importlib.metadata.version(distribution)
            checks.append(DiagnosticCheck(f"dependency:{distribution}", "pass", version))
        except importlib.metadata.PackageNotFoundError:
            checks.append(DiagnosticCheck(f"dependency:{distribution}", "fail", "not installed"))
    for distribution in optional:
        try:
            version = importlib.metadata.version(distribution)
            checks.append(DiagnosticCheck(f"optional:{distribution}", "pass", version))
        except importlib.metadata.PackageNotFoundError:
            checks.append(
                DiagnosticCheck(
                    f"optional:{distribution}",
                    "warn",
                    "not installed; required only by later phases",
                )
            )
    return checks


def _path_check(
    name: str,
    path: Path | None,
    *,
    require_write: bool = False,
    strict_paths: bool = False,
) -> DiagnosticCheck:
    if path is None:
        return DiagnosticCheck(name, "warn", "not configured")
    resolved = path.resolve(strict=False)
    if not resolved.exists():
        status: CheckStatus = "fail" if strict_paths else "warn"
        return DiagnosticCheck(name, status, f"configured path does not exist: {resolved}")
    readable = os.access(resolved, os.R_OK)
    writable = os.access(resolved, os.W_OK) if require_write else True
    if not readable or not writable:
        permissions = "read/write" if require_write else "read"
        return DiagnosticCheck(name, "fail", f"missing {permissions} permission: {resolved}")
    permissions = "read/write" if require_write else "read"
    return DiagnosticCheck(name, "pass", f"{permissions} access: {resolved}")


def _gpu_check() -> DiagnosticCheck:
    try:
        import torch
    except ImportError:
        return DiagnosticCheck("gpu", "warn", "PyTorch not installed in the common-base core")

    if torch.cuda.is_available():
        device_count = torch.cuda.device_count()
        return DiagnosticCheck("gpu", "pass", f"CUDA available; devices={device_count}")
    return DiagnosticCheck("gpu", "warn", "CUDA unavailable; CPU execution remains supported")


def run_doctor(
    settings: ProjectSettings,
    *,
    project_root: Path = PROJECT_ROOT,
    strict_paths: bool = False,
) -> DoctorReport:
    """Inspect versions, paths, permissions, data availability and GPU read-only."""

    checks: list[DiagnosticCheck] = [_python_check()]
    checks.extend(_dependency_checks())
    checks.append(_path_check("project_root", project_root))
    checks.extend(
        (
            _path_check("project_data_root", settings.paths.project_data_root),
            _path_check(
                "artifact_root",
                settings.paths.artifact_root,
                require_write=True,
                strict_paths=strict_paths,
            ),
            _path_check(
                "sec_fundamentals_root",
                settings.paths.sec_fundamentals_root,
                strict_paths=strict_paths,
            ),
            _path_check(
                "sec_model_interface",
                settings.paths.sec_model_interface_path,
                strict_paths=strict_paths,
            ),
            _path_check(
                "sec_model_contract",
                settings.paths.sec_model_contract_path,
                strict_paths=strict_paths,
            ),
            _path_check(
                "sec_eligible_universe",
                settings.paths.sec_eligible_universe_path,
                strict_paths=strict_paths,
            ),
            _path_check(
                "sec_membership_pit",
                settings.paths.sec_membership_pit_path,
                strict_paths=strict_paths,
            ),
            _path_check(
                "sec_model_quality",
                settings.paths.sec_model_quality_path,
                strict_paths=strict_paths,
            ),
            _path_check(
                "sec_certification",
                settings.paths.sec_certification_path,
                strict_paths=strict_paths,
            ),
        )
    )
    checks.append(_gpu_check())
    return DoctorReport(tuple(checks))
