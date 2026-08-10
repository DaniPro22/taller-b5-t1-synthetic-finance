"""Portable manifest and safe payload tests with a test-only generator."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from synthfinance.data.schemas import SplitName
from synthfinance.models.checkpoints import (
    CHECKPOINT_MANIFEST_NAME,
    CheckpointError,
    checkpoint_directory,
    create_manifest,
    initialize_run_directory,
    load_manifest,
    resolve_run_directory,
    write_manifest,
)
from synthfinance.models.contracts import CalendarId, GenerationMode, RunContext

HASH = "1" * 64
CURRENT_CONTRACT_VERSION = "2.0.1"


class CheckpointProbe:
    """Test-only safe NumPy payload, never registered as a product generator."""

    def __init__(self, weights: np.ndarray) -> None:
        self.weights = weights.astype("float32")

    def save(self, checkpoint_dir: Path) -> None:
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        payload = checkpoint_dir / "weights.npz"
        np.savez(payload, weights=self.weights)
        manifest = create_manifest(
            checkpoint_dir=checkpoint_dir,
            payload_paths=(payload,),
            metadata={
                "contract_version": CURRENT_CONTRACT_VERSION,
                "generator_id": "checkpoint_probe",
                "implementation_version": "test-1",
                "framework": "numpy",
                "framework_version": np.__version__,
                "config_hash": HASH,
                "input_feature_schema_hash": HASH,
                "generated_feature_schema_hash": HASH,
                "transform_state_hash": HASH,
                "constraint_registry_hash": HASH,
                "train_split_hash": HASH,
                "validation_split_hash": HASH,
                "seed": 20260731,
                "mode": GenerationMode.CAUSAL,
                "calendar_id": CalendarId.XNYS,
            },
        )
        write_manifest(checkpoint_dir, manifest)

    @classmethod
    def load(cls, checkpoint_dir: Path) -> CheckpointProbe:
        load_manifest(
            checkpoint_dir,
            expected_generator_id="checkpoint_probe",
            expected_contract_version=CURRENT_CONTRACT_VERSION,
            expected_input_feature_schema_hash=HASH,
            expected_generated_feature_schema_hash=HASH,
        )
        with np.load(checkpoint_dir / "weights.npz", allow_pickle=False) as payload:
            return cls(payload["weights"])


def test_checkpoint_save_load_round_trip(tmp_path: Path) -> None:
    run = Path("artifacts/runs/test-run/models/checkpoint_probe")
    checkpoint = checkpoint_directory(run, "best", project_root=tmp_path)
    original = CheckpointProbe(np.array([1.0, 2.0], dtype="float32"))
    original.save(checkpoint)
    loaded = CheckpointProbe.load(checkpoint)
    assert np.array_equal(original.weights, loaded.weights)
    assert (checkpoint / CHECKPOINT_MANIFEST_NAME).is_file()


def test_checkpoint_rejects_schema_mismatch_and_corrupt_hash(tmp_path: Path) -> None:
    run = Path("artifacts/runs/test-run/models/checkpoint_probe")
    checkpoint = checkpoint_directory(run, "best", project_root=tmp_path)
    CheckpointProbe(np.array([1.0], dtype="float32")).save(checkpoint)
    with pytest.raises(CheckpointError, match="generated_feature_schema_hash"):
        load_manifest(checkpoint, expected_generated_feature_schema_hash="2" * 64)
    (checkpoint / "weights.npz").write_bytes(b"corrupt")
    with pytest.raises(CheckpointError, match="corrupt"):
        load_manifest(checkpoint)


def test_checkpoint_2_0_0_is_rejected_under_contract_2_0_1(tmp_path: Path) -> None:
    run = Path("artifacts/runs/test-run/models/checkpoint_probe")
    checkpoint = checkpoint_directory(run, "legacy", project_root=tmp_path)
    checkpoint.mkdir(parents=True)
    payload = checkpoint / "weights.npz"
    np.savez(payload, weights=np.array([1.0], dtype="float32"))
    manifest = create_manifest(
        checkpoint_dir=checkpoint,
        payload_paths=(payload,),
        metadata={
            "contract_version": "2.0.0",
            "generator_id": "checkpoint_probe",
            "implementation_version": "test-legacy",
            "framework": "numpy",
            "framework_version": np.__version__,
            "config_hash": HASH,
            "input_feature_schema_hash": HASH,
            "generated_feature_schema_hash": HASH,
            "transform_state_hash": HASH,
            "constraint_registry_hash": HASH,
            "train_split_hash": HASH,
            "validation_split_hash": HASH,
            "seed": 20260731,
            "mode": GenerationMode.CAUSAL,
            "calendar_id": CalendarId.XNYS,
        },
    )
    write_manifest(checkpoint, manifest)

    with pytest.raises(CheckpointError, match="contract_version is incompatible"):
        load_manifest(checkpoint, expected_contract_version=CURRENT_CONTRACT_VERSION)


@pytest.mark.parametrize(
    "unsafe",
    [Path("../outside"), Path("data/run"), Path("C:/personal/run")],
)
def test_run_directory_rejects_path_traversal(unsafe: Path, tmp_path: Path) -> None:
    with pytest.raises(CheckpointError):
        resolve_run_directory(unsafe, project_root=tmp_path)


def test_payload_outside_checkpoint_is_rejected(tmp_path: Path) -> None:
    checkpoint = tmp_path / "checkpoint"
    checkpoint.mkdir()
    outside = tmp_path / "outside.npz"
    np.savez(outside, weights=np.array([1.0]))
    with pytest.raises(CheckpointError, match="outside"):
        create_manifest(
            checkpoint_dir=checkpoint,
            payload_paths=(outside,),
            metadata={},
        )


def test_run_skeleton_is_portable_and_rejects_secrets(tmp_path: Path) -> None:
    context = RunContext(
        run_id="test-run",
        generator_id="generator_a",
        mode=GenerationMode.CAUSAL,
        calendar_id=CalendarId.XNYS,
        base_seed=20260731,
        split=SplitName.TRAIN,
        config_hash=HASH,
        data_manifest_hashes=(("panel", HASH),),
        transform_state_hash=HASH,
        constraint_registry_hash=HASH,
        input_feature_schema_hash=HASH,
        generated_feature_schema_hash=HASH,
        run_dir=Path("artifacts/runs/test-run/models/generator_a"),
    )
    run_dir = initialize_run_directory(context, {"learning_rate": 0.01}, project_root=tmp_path)
    assert (run_dir / "manifest.json").is_file()
    assert (run_dir / "config_snapshot.json").is_file()
    assert (run_dir / "checkpoints").is_dir()
    assert (run_dir / "logs").is_dir()
    with pytest.raises(CheckpointError, match="secret"):
        initialize_run_directory(context, {"api_key": "never"}, project_root=tmp_path)
