"""Portable, hash-verified checkpoint manifests without arbitrary pickle."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from synthfinance.models.contracts import (
    CalendarId,
    GenerationMode,
    RunContext,
    TrainingResult,
)
from synthfinance.settings import PROJECT_ROOT

CHECKPOINT_MANIFEST_NAME = "checkpoint_manifest.json"


class CheckpointError(ValueError):
    """Raised when a checkpoint is unsafe, corrupt or contract-incompatible."""


class PayloadFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes: int = Field(ge=0)

    @model_validator(mode="after")
    def safe_payload(self) -> PayloadFile:
        path = Path(self.path)
        if path.is_absolute() or ".." in path.parts or path.suffix.lower() in {".pkl", ".pickle"}:
            raise ValueError("payload path is unsafe or uses forbidden arbitrary pickle")
        return self


class CheckpointManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: str
    generator_id: str
    implementation_version: str
    framework: str
    framework_version: str
    config_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    input_feature_schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    generated_feature_schema_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    transform_state_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    constraint_registry_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    train_split_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    validation_split_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    seed: int = Field(ge=0)
    mode: GenerationMode
    calendar_id: CalendarId
    created_at: datetime
    payload_files: tuple[PayloadFile, ...]

    @model_validator(mode="after")
    def validate_created_at_and_payloads(self) -> CheckpointManifest:
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        paths = [payload.path for payload in self.payload_files]
        if not paths or len(paths) != len(set(paths)):
            raise ValueError("checkpoint requires unique payload files")
        return self


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_run_directory(relative_run_dir: Path, *, project_root: Path = PROJECT_ROOT) -> Path:
    if relative_run_dir.is_absolute() or ".." in relative_run_dir.parts:
        raise CheckpointError("run directory must be a safe project-relative path")
    expected_prefix = Path("artifacts") / "runs"
    try:
        relative_run_dir.relative_to(expected_prefix)
    except ValueError as exc:
        raise CheckpointError("writes are confined to artifacts/runs") from exc
    resolved_root = project_root.resolve()
    resolved = (resolved_root / relative_run_dir).resolve()
    try:
        resolved.relative_to((resolved_root / expected_prefix).resolve())
    except ValueError as exc:
        raise CheckpointError("resolved run directory escaped artifacts/runs") from exc
    return resolved


def checkpoint_directory(
    run_dir: Path,
    checkpoint_name: str,
    *,
    project_root: Path = PROJECT_ROOT,
) -> Path:
    if not checkpoint_name or Path(checkpoint_name).name != checkpoint_name:
        raise CheckpointError("checkpoint_name must be one portable path segment")
    return (
        resolve_run_directory(run_dir, project_root=project_root) / "checkpoints" / checkpoint_name
    )


def _reject_secrets_or_absolute_paths(payload: Any, location: str = "root") -> None:
    if isinstance(payload, dict):
        for key, value in payload.items():
            lowered = str(key).lower()
            if any(marker in lowered for marker in ("api_key", "secret", "password", "token")):
                raise CheckpointError(f"secret-like field is forbidden: {location}.{key}")
            _reject_secrets_or_absolute_paths(value, f"{location}.{key}")
    elif isinstance(payload, (list, tuple)):
        for index, value in enumerate(payload):
            _reject_secrets_or_absolute_paths(value, f"{location}[{index}]")
    elif isinstance(payload, str):
        path = Path(payload)
        if path.is_absolute() or (len(payload) > 2 and payload[1:3] in {":/", ":\\"}):
            raise CheckpointError(f"absolute path is forbidden: {location}")


def initialize_run_directory(
    context: RunContext,
    config_snapshot: dict[str, Any],
    *,
    project_root: Path = PROJECT_ROOT,
) -> Path:
    """Create the portable run skeleton without silent incompatibility."""

    _reject_secrets_or_absolute_paths(config_snapshot)
    run_dir = resolve_run_directory(context.run_dir, project_root=project_root)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "checkpoints").mkdir(exist_ok=True)
    (run_dir / "logs").mkdir(exist_ok=True)
    manifest_payload = {
        "run_id": context.run_id,
        "generator_id": context.generator_id,
        "mode": context.mode.value,
        "calendar_id": context.calendar_id.value,
        "base_seed": context.base_seed,
        "split": context.split.value,
        "config_hash": context.config_hash,
        "data_manifest_hashes": dict(context.data_manifest_hashes),
        "transform_state_hash": context.transform_state_hash,
        "constraint_registry_hash": context.constraint_registry_hash,
        "input_feature_schema_hash": context.input_feature_schema_hash,
        "generated_feature_schema_hash": context.generated_feature_schema_hash,
        "as_of_timestamp": (
            context.as_of_timestamp.isoformat() if context.as_of_timestamp else None
        ),
        "paths_are_relative_to_run_directory": True,
    }
    files = {"manifest.json": manifest_payload, "config_snapshot.json": config_snapshot}
    for filename, payload in files.items():
        path = run_dir / filename
        encoded = json.dumps(payload, indent=2, sort_keys=True)
        if path.exists() and path.read_text(encoding="utf-8") != encoded:
            raise CheckpointError(f"refusing to overwrite incompatible {filename}")
        if not path.exists():
            path.write_text(encoded, encoding="utf-8")
    return run_dir


def write_training_result(run_dir: Path, result: TrainingResult) -> Path:
    """Persist loss curves as JSON data, never as a framework object."""

    path = run_dir / "training_result.json"
    payload = {
        **result.__dict__,
        "checkpoint_relative_path": (
            str(result.checkpoint_relative_path) if result.checkpoint_relative_path else None
        ),
    }
    encoded = json.dumps(payload, indent=2, sort_keys=True)
    if path.exists() and path.read_text(encoding="utf-8") != encoded:
        raise CheckpointError("refusing to overwrite incompatible training_result.json")
    if not path.exists():
        path.write_text(encoded, encoding="utf-8")
    return path


def create_manifest(
    *,
    checkpoint_dir: Path,
    payload_paths: tuple[Path, ...],
    metadata: dict[str, Any],
) -> CheckpointManifest:
    payloads: list[PayloadFile] = []
    resolved_checkpoint = checkpoint_dir.resolve()
    for path in payload_paths:
        resolved = path.resolve()
        try:
            relative = resolved.relative_to(resolved_checkpoint)
        except ValueError as exc:
            raise CheckpointError("checkpoint payload is outside checkpoint directory") from exc
        if not resolved.is_file():
            raise CheckpointError(f"checkpoint payload is absent: {relative}")
        payloads.append(
            PayloadFile(
                path=relative.as_posix(),
                sha256=file_sha256(resolved),
                bytes=resolved.stat().st_size,
            )
        )
    return CheckpointManifest.model_validate(
        {**metadata, "created_at": datetime.now(UTC), "payload_files": payloads}
    )


def write_manifest(checkpoint_dir: Path, manifest: CheckpointManifest) -> Path:
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    path = checkpoint_dir / CHECKPOINT_MANIFEST_NAME
    if path.exists():
        existing = load_manifest(checkpoint_dir)
        if existing != manifest:
            raise CheckpointError("refusing to overwrite an incompatible checkpoint")
        return path
    path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return path


def load_manifest(
    checkpoint_dir: Path,
    *,
    expected_generator_id: str | None = None,
    expected_contract_version: str | None = None,
    expected_input_feature_schema_hash: str | None = None,
    expected_generated_feature_schema_hash: str | None = None,
) -> CheckpointManifest:
    path = checkpoint_dir / CHECKPOINT_MANIFEST_NAME
    if not path.is_file():
        raise CheckpointError("checkpoint_manifest.json is absent")
    try:
        manifest = CheckpointManifest.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise CheckpointError(f"invalid checkpoint manifest: {exc}") from exc
    expected = (
        ("generator_id", expected_generator_id),
        ("contract_version", expected_contract_version),
        ("input_feature_schema_hash", expected_input_feature_schema_hash),
        ("generated_feature_schema_hash", expected_generated_feature_schema_hash),
    )
    for field_name, value in expected:
        if value is not None and getattr(manifest, field_name) != value:
            raise CheckpointError(f"checkpoint {field_name} is incompatible")
    resolved_checkpoint = checkpoint_dir.resolve()
    for payload in manifest.payload_files:
        path = (resolved_checkpoint / payload.path).resolve()
        try:
            path.relative_to(resolved_checkpoint)
        except ValueError as exc:
            raise CheckpointError("checkpoint payload path traversal detected") from exc
        if not path.is_file():
            raise CheckpointError(f"checkpoint payload is absent: {payload.path}")
        if path.stat().st_size != payload.bytes or file_sha256(path) != payload.sha256:
            raise CheckpointError(f"checkpoint payload hash is corrupt: {payload.path}")
    return manifest
