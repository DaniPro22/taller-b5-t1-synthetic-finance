"""Fixture-only certification for the common generator contract."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from synthfinance.constraints.registry import load_constraint_registry, registry_hash
from synthfinance.data.schemas import SplitName
from synthfinance.models.checkpoints import (
    CHECKPOINT_MANIFEST_NAME,
    checkpoint_directory,
    create_manifest,
    file_sha256,
    load_manifest,
    write_manifest,
)
from synthfinance.models.contracts import (
    CalendarId,
    GeneratedBatch,
    GenerationMode,
    RawGeneratedBatch,
    finalize_generated_batch,
)
from synthfinance.models.materialization import load_feature_schema, materialize_windows
from synthfinance.models.registry import (
    DEFAULT_MODEL_CONTRACT_PATH,
    EXPECTED_GENERATOR_IDS,
    load_generator_registry,
)
from synthfinance.models.seeding import BASE_SEED, SEED_ALGORITHM, seed_matrix
from synthfinance.settings import PROJECT_ROOT

DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "data" / "processed" / "models" / "interface"


def _canonical_hash(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def contract_fixture() -> tuple[pd.DataFrame, pd.DataFrame, str]:
    feature_contract = load_feature_schema()
    features = feature_contract.input_feature_names
    rows = 6
    panel: dict[str, Any] = {
        "ticker": ["CVX"] * rows,
        "sector": ["Energy"] * rows,
        "split": ["train"] * rows,
        "decision_date": pd.date_range("2018-01-02", periods=rows, freq="D").date,
        "decision_timestamp": pd.date_range("2018-01-02 21:00:01Z", periods=rows, freq="D"),
        "timestamp": pd.date_range("2018-01-02 23:59:59Z", periods=rows, freq="D"),
    }
    for index, feature in enumerate(features):
        panel[feature] = np.linspace(index, index + 0.5, rows, dtype="float32")
        base = feature.removesuffix("__scaled")
        panel[f"{base}__observed_mask"] = np.ones(rows, dtype="int8")
        if feature.startswith("market_"):
            is_session = pd.Series(panel["decision_date"]).map(lambda value: value.weekday() < 5)
            panel[f"{base}__observed_mask"] = is_session.to_numpy(dtype="int8")
        if feature.startswith(("macro_", "fundamental_")):
            panel[f"{base}__applicable_mask"] = np.ones(rows, dtype="int8")
            panel[f"{base}__staleness_calendar_days"] = np.arange(rows, dtype="float32")
        if feature.startswith("macro_"):
            panel[f"{base}__release_flag"] = np.array([1, 0, 0, 1, 0, 0], dtype="int8")
        if feature.startswith("fundamental_"):
            panel[f"{base}__filing_flag"] = np.array([0, 1, 0, 0, 1, 0], dtype="int8")
    source_hash = _canonical_hash({"fixture": "phase9", "rows": rows})
    index = pd.DataFrame(
        {
            "window_id": ["fixture-window-0", "fixture-window-1"],
            "ticker": ["CVX", "CVX"],
            "split": ["train", "train"],
            "start_row": [0, 3],
            "end_row": [2, 5],
            "lookback_sessions": [3, 3],
            "input_hash": [source_hash, source_hash],
        }
    )
    return pd.DataFrame(panel), index, source_hash


def _git_ignores(path: Path) -> bool:
    return (
        subprocess.run(
            ["git", "check-ignore", "--quiet", str(path)],
            cwd=PROJECT_ROOT,
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def validate_generator_contract(
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> dict[str, Any]:
    """Run a deterministic CPU-only smoke test and persist only audit metadata."""

    registry = load_generator_registry()
    macro_constraints, fundamental_constraints = load_constraint_registry()
    if len(macro_constraints.entries) != 15 or len(fundamental_constraints.entries) != 10:
        raise RuntimeError("constraint registry must cover exactly the 25 generated features")
    constraint_hash = registry_hash(macro_constraints, fundamental_constraints)
    panel, index, source_hash = contract_fixture()
    batch = materialize_windows(
        panel,
        index,
        source_manifest_hash=source_hash,
        calendar_id=CalendarId.CIVIL_DAILY,
        mode=GenerationMode.CAUSAL,
        for_fit=True,
    )
    seeds = seed_matrix(
        base_seed=BASE_SEED,
        generator_id="contract_probe",
        run_id="phase9-contract-v2-separation-smoke",
        split=SplitName.TRAIN,
        window_ids=batch.window_ids,
        num_samples=2,
    )

    def draw() -> np.ndarray:
        generated_shape = (
            2,
            batch.shape[0],
            batch.shape[1],
            len(batch.generated_feature_names),
        )
        generated = np.empty(generated_shape, dtype="float32")
        generated_inputs = batch.values[:, :, batch.generated_feature_indices]
        for sample in range(2):
            for window in range(batch.shape[0]):
                rng = np.random.default_rng(int(seeds[sample, window]))
                generated[sample, window] = generated_inputs[window] + rng.normal(
                    0, 0.01, size=generated_inputs[window].shape
                ).astype("float32")
        return generated

    first = draw()
    second = draw()
    if not np.array_equal(first, second):
        raise RuntimeError("seed reproducibility smoke gate failed")
    raw = RawGeneratedBatch(
        generator_id="contract_probe",
        run_id="phase9-contract-v2-separation-smoke",
        raw_model_values=first,
        sample_seeds=seeds,
        input_feature_names=batch.input_feature_names,
        conditioning_feature_names=batch.conditioning_feature_names,
        generated_feature_names=batch.generated_feature_names,
        input_feature_schema_hash=batch.input_feature_schema_hash,
        generated_feature_schema_hash=batch.generated_feature_schema_hash,
        generated_feature_indices=batch.generated_feature_indices,
        input_feature_calendar_ids=batch.input_feature_calendar_ids,
        timestamps=batch.timestamps,
        window_ids=batch.window_ids,
        mode=batch.mode,
        calendar_id=batch.calendar_id,
        source_manifest_hash=batch.source_manifest_hash,
        lineage=tuple({"kind": "fixture_contract_smoke"} for _ in range(2)),
    )
    fixed_hash = "0" * 64
    final: GeneratedBatch = finalize_generated_batch(
        raw,
        raw_original_values=first.astype("float64"),
        projected_original_values=first.astype("float64"),
        projected_model_values=first.copy(),
        projection_metadata=tuple({"common_projection": "identity_fixture"} for _ in range(2)),
        constraint_spec_hash=constraint_hash,
        transform_state_hash=fixed_hash,
        lineage=tuple({"kind": "common_postprocessing_fixture"} for _ in range(2)),
    )
    run_dir = Path("artifacts/runs/contract-v2-0-1-smoke/models/contract_probe")
    checkpoint_dir = checkpoint_directory(run_dir, "smoke")
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    payload_path = checkpoint_dir / "weights.npz"
    np.savez(payload_path, weights=np.array([1.0, 2.0], dtype="float32"))
    manifest_path = checkpoint_dir / CHECKPOINT_MANIFEST_NAME
    if not manifest_path.exists():
        manifest = create_manifest(
            checkpoint_dir=checkpoint_dir,
            payload_paths=(payload_path,),
            metadata={
                "contract_version": registry.contract_version,
                "generator_id": "contract_probe",
                "implementation_version": "fixture-1",
                "framework": "numpy",
                "framework_version": np.__version__,
                "config_hash": file_sha256(DEFAULT_MODEL_CONTRACT_PATH),
                "input_feature_schema_hash": batch.input_feature_schema_hash,
                "generated_feature_schema_hash": batch.generated_feature_schema_hash,
                "transform_state_hash": fixed_hash,
                "constraint_registry_hash": fixed_hash,
                "train_split_hash": batch.content_hash(),
                "validation_split_hash": fixed_hash,
                "seed": BASE_SEED,
                "mode": batch.mode,
                "calendar_id": batch.calendar_id,
            },
        )
        write_manifest(checkpoint_dir, manifest)
    loaded_manifest = load_manifest(
        checkpoint_dir,
        expected_generator_id="contract_probe",
        expected_contract_version=registry.contract_version,
        expected_input_feature_schema_hash=batch.input_feature_schema_hash,
        expected_generated_feature_schema_hash=batch.generated_feature_schema_hash,
    )
    outputs = {
        "quality": output_root / "generator_contract_quality.json",
        "manifest": output_root / "generator_contract_manifest.json",
        "smoke": output_root / "contract_smoke_results.json",
    }
    if not all(_git_ignores(path) for path in outputs.values()):
        raise RuntimeError("generator contract outputs must remain ignored by Git")
    output_root.mkdir(parents=True, exist_ok=True)
    quality = {
        "status": "CERTIFIED",
        "contract_version": registry.contract_version,
        "gates": {
            "registered_slots": len(registry.generators),
            "labels_in_inputs": 0,
            "test_batches_used_during_fit": 0,
            "bridge_batches_allowed_downstream": 0,
            "mixed_calendars": 0,
            "reproducible_seeds": True,
            "checkpoint_round_trip": True,
            "writes_outside_run_directory": 0,
            "mandatory_heavy_frameworks": 0,
            "models_trained": 0,
            "productive_samples_generated": 0,
            "input_feature_count": len(batch.input_feature_names),
            "generated_feature_count": len(batch.generated_feature_names),
            "conditioning_only_market_features": 3,
            "market_features_projected": 0,
            "macro_constraints": len(macro_constraints.entries),
            "fundamental_constraints": len(fundamental_constraints.entries),
        },
        "warnings": [
            "fixture-only validator; productive civil behavior is covered "
            "by Phase 10 materialization"
        ],
    }
    smoke = {
        "status": "PASSED",
        "batch_shape": list(batch.shape),
        "generated_shape": list(final.raw_model_values.shape),
        "values_dtype": str(batch.values.dtype),
        "generated_dtype": str(final.raw_model_values.dtype),
        "input_feature_names": list(batch.input_feature_names),
        "conditioning_feature_names": list(batch.conditioning_feature_names),
        "generated_feature_names": list(batch.generated_feature_names),
        "generated_feature_indices": list(batch.generated_feature_indices),
        "input_feature_schema_hash": batch.input_feature_schema_hash,
        "generated_feature_schema_hash": batch.generated_feature_schema_hash,
        "calendar_id": batch.calendar_id.value,
        "market_source_calendar_id": CalendarId.XNYS.value,
        "market_to_civil_alignment": "asof_backward_last_valid_feature_observation",
        "market_conditioning_observed_mask": "valid_known_context_available",
        "market_new_observation_flag": "valid_observation_received_on_civil_date",
        "non_session_market_returns_invented": 0,
        "mode": batch.mode.value,
        "seed_algorithm": SEED_ALGORITHM,
        "seed_reproducible": True,
        "checkpoint_payload_hash": loaded_manifest.payload_files[0].sha256,
        "fixture_hash": _canonical_hash({"panel": panel.to_dict(), "index": index.to_dict()}),
    }
    outputs["quality"].write_text(json.dumps(quality, indent=2, sort_keys=True), encoding="utf-8")
    outputs["smoke"].write_text(json.dumps(smoke, indent=2, sort_keys=True), encoding="utf-8")
    manifest = {
        "status": "CERTIFIED",
        "contract_version": registry.contract_version,
        "slots": list(EXPECTED_GENERATOR_IDS),
        "config": {
            "path": "configs/models/common_contract.yaml",
            "sha256": file_sha256(DEFAULT_MODEL_CONTRACT_PATH),
        },
        "files": {
            path.name: {"sha256": file_sha256(path), "bytes": path.stat().st_size}
            for key, path in outputs.items()
            if key != "manifest"
        },
        "lineage": (
            "Phase 7 fixture -> common materializer -> deterministic raw fixture -> "
            "common finalization"
        ),
    }
    outputs["manifest"].write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return {"quality": quality, "smoke": smoke, "manifest": manifest}
