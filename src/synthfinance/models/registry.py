"""Validated lazy registry for the four neutral generator slots."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from synthfinance.models.base import BaseSyntheticGenerator
from synthfinance.models.contracts import CalendarId, GenerationMode
from synthfinance.settings import PROJECT_ROOT

DEFAULT_MODEL_CONTRACT_PATH = PROJECT_ROOT / "configs" / "models" / "common_contract.yaml"
EXPECTED_GENERATOR_IDS = ("generator_a", "generator_b", "generator_c", "generator_d")


class GeneratorRegistryError(ValueError):
    """Raised when a generator registration contradicts the frozen contract."""


class GeneratorEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    generator_id: str = Field(pattern=r"^generator_[a-d]$")
    contract_version: str
    implementation_status: Literal["stub", "implemented"]
    supported_modes: tuple[GenerationMode, ...]
    supported_calendars: tuple[CalendarId, ...]
    framework: str | None
    capabilities: tuple[str, ...]
    owner: str | None
    config_path: str
    class_path: str


class GeneratorRegistry(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    contract_version: str
    generators: tuple[GeneratorEntry, ...]

    @model_validator(mode="after")
    def exact_unique_slots(self) -> GeneratorRegistry:
        ids = tuple(entry.generator_id for entry in self.generators)
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate generator_id in registry")
        if set(ids) != set(EXPECTED_GENERATOR_IDS) or len(ids) != 4:
            raise ValueError("registry must contain exactly generator_a through generator_d")
        if any(entry.contract_version != self.contract_version for entry in self.generators):
            raise ValueError("generator entry contract_version mismatch")
        return self

    def get(self, generator_id: str) -> GeneratorEntry:
        for entry in self.generators:
            if entry.generator_id == generator_id:
                return entry
        raise GeneratorRegistryError(f"unregistered generator_id: {generator_id}")

    def implementation_class(self, generator_id: str) -> type[BaseSyntheticGenerator]:
        entry = self.get(generator_id)
        module_name, separator, class_name = entry.class_path.partition(":")
        if not separator:
            raise GeneratorRegistryError(f"invalid class_path for {generator_id}")
        module = importlib.import_module(module_name)
        implementation = getattr(module, class_name, None)
        if not isinstance(implementation, type) or not issubclass(
            implementation, BaseSyntheticGenerator
        ):
            raise GeneratorRegistryError(f"{entry.class_path} is not a generator class")
        if implementation.generator_id != generator_id:
            raise GeneratorRegistryError("class generator_id differs from registry")
        if implementation.get_contract_version() != self.contract_version:
            raise GeneratorRegistryError("implementation contract_version mismatch")
        return implementation


def load_generator_registry(path: Path = DEFAULT_MODEL_CONTRACT_PATH) -> GeneratorRegistry:
    if not path.is_file():
        raise GeneratorRegistryError(f"generator contract does not exist: {path}")
    try:
        payload: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
        registry = GeneratorRegistry.model_validate(payload)
    except (OSError, UnicodeError, yaml.YAMLError, ValueError) as exc:
        raise GeneratorRegistryError(f"invalid generator registry {path}: {exc}") from exc
    for generator_id in EXPECTED_GENERATOR_IDS:
        registry.implementation_class(generator_id)
    return registry
