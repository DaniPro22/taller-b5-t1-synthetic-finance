"""Framework-agnostic contracts for the four future generators."""

from synthfinance.models.base import BaseSyntheticGenerator
from synthfinance.models.contracts import GeneratedBatch, RawGeneratedBatch, WindowBatch

__all__ = ["BaseSyntheticGenerator", "GeneratedBatch", "RawGeneratedBatch", "WindowBatch"]
