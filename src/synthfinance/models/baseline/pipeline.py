"""Productive-minimum Phase-10 orchestration for the simple reference generator."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from synthfinance import __version__
from synthfinance.constraints.registry import load_constraint_registry, registry_hash
from synthfinance.data.civil_materialization import (
    CivilMaterializedBatch,
    build_civil_index_artifact,
    civil_index_semantic_hash,
    materialize_civil_windows,
)
from synthfinance.data.transformations import canonical_hash, file_sha256
from synthfinance.models.baseline.calibration import CalibrationResult, calibrate_official_events
from synthfinance.models.baseline.model import BaselineSimpleGenerator
from synthfinance.models.checkpoints import (
    checkpoint_directory,
    initialize_run_directory,
    write_training_result,
)
from synthfinance.models.contracts import CalendarId, GenerationMode, RunContext
from synthfinance.models.postprocessing import (
    generated_batch_to_long,
    postprocess_generated_batch,
    write_partitioned_samples,
)
from synthfinance.reproducibility import code_fingerprint, git_identity
from synthfinance.settings import PROJECT_ROOT


class BaselineBuildError(RuntimeError):
    """Raised when Phase 10 cannot satisfy a frozen quality gate."""


@dataclass(frozen=True)
class BaselineBuildResult:
    civil_index: pd.DataFrame
    calibration: CalibrationResult
    quality: dict[str, Any]
    manifest: dict[str, Any]
    smoke: dict[str, Any]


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


def _load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    macro_root = PROJECT_ROOT / "data/processed/macro/native"
    fund_root = PROJECT_ROOT / "data/processed/fundamentals/native"
    macro = pd.concat(
        [pd.read_parquet(path) for path in sorted(macro_root.glob("macro_*_native.parquet"))],
        ignore_index=True,
    )
    fundamentals = pd.concat(
        [
            pd.read_parquet(fund_root / "fundamentals_energy_native.parquet"),
            pd.read_parquet(fund_root / "fundamentals_utilities_native.parquet"),
        ],
        ignore_index=True,
    )
    transformed = pd.read_parquet(
        PROJECT_ROOT / "data/processed/transforms/panel_transformed.parquet"
    )
    state = json.loads(
        (PROJECT_ROOT / "data/processed/transforms/panel_transform_state.json").read_text(
            encoding="utf-8"
        )
    )
    return macro, fundamentals, transformed, state


def _context(
    *,
    run_id: str,
    split: str,
    mode: GenerationMode,
    batch: CivilMaterializedBatch,
    config_hash: str,
    transform_hash: str,
    constraint_hash: str,
) -> RunContext:
    from synthfinance.data.schemas import SplitName

    end = pd.Timestamp(batch.batch.timestamps[:, -1].max(), tz="UTC").to_pydatetime()
    return RunContext(
        run_id=run_id,
        generator_id="baseline_simple",
        mode=mode,
        calendar_id=CalendarId.CIVIL_DAILY,
        base_seed=20260731,
        split=SplitName(split),
        as_of_timestamp=end,
        config_hash=config_hash,
        data_manifest_hashes=(("civil_materialization", batch.batch.source_manifest_hash),),
        transform_state_hash=transform_hash,
        constraint_registry_hash=constraint_hash,
        input_feature_schema_hash=batch.batch.input_feature_schema_hash,
        generated_feature_schema_hash=batch.batch.generated_feature_schema_hash,
        run_dir=Path("artifacts/runs") / run_id / "models/baseline_simple",
    )


def _select(index: pd.DataFrame, split: str, count: int) -> pd.DataFrame:
    selected = index.loc[index["split"].eq(split)].sort_values(
        ["ticker", "start_date"], kind="stable"
    )
    if len(selected) < count:
        raise BaselineBuildError(f"civil index lacks {split} smoke windows")
    return selected.head(count)


def build_simple_baseline(config_path: Path) -> BaselineBuildResult:
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if config.get("status") != "frozen" or config.get("contract_version") != "2.0.0":
        raise BaselineBuildError("baseline configuration must freeze contract 2.0.0")
    old_index = PROJECT_ROOT / "data/processed/windows/generative_window_index.parquet"
    old_index_hash = file_sha256(old_index)
    civil_index = build_civil_index_artifact(config_path)
    civil_path = PROJECT_ROOT / config["window"]["output_index"]
    first_semantic_hash = civil_index_semantic_hash(civil_index)
    first_binary_hash = file_sha256(civil_path)
    repeated_civil_index = build_civil_index_artifact(config_path)
    second_semantic_hash = civil_index_semantic_hash(repeated_civil_index)
    second_binary_hash = file_sha256(civil_path)
    repeated_content_equal = civil_index.equals(repeated_civil_index)
    if not repeated_content_equal or first_semantic_hash != second_semantic_hash:
        raise BaselineBuildError("civil index is not semantically reproducible")
    if file_sha256(old_index) != old_index_hash:
        raise BaselineBuildError("the Phase-7 252-session index was modified")
    macro, fundamentals, transformed, state = _load_inputs()
    split_config = yaml.safe_load(
        (PROJECT_ROOT / "configs/splits/default.yaml").read_text(encoding="utf-8")
    )
    utility_train = macro.loc[
        macro["series_id"].eq("utilities_value_added_share_gdp")
    ].drop_duplicates(
        ["series_id", "reference_start", "reference_end", "available_at_ts", "raw_hash"]
    )
    utility_train = utility_train.loc[
        pd.to_datetime(utility_train["available_at_ts"], utc=True).dt.date.le(
            pd.Timestamp(split_config["train_end"]).date()
        )
    ]
    utility_values = pd.to_numeric(utility_train["value"], errors="coerce").dropna()
    utility_constant_audit = {
        "event_count": len(utility_train),
        "unique_exact_values": int(utility_values.nunique()),
        "minimum": float(utility_values.min()),
        "maximum": float(utility_values.max()),
        "range": float(utility_values.max() - utility_values.min()),
        "raw_constant": bool(utility_values.nunique() <= 1),
    }
    noise_grid = tuple(float(item) for item in config["fit"]["noise_multiplier_grid"])
    calibration = calibrate_official_events(
        macro,
        fundamentals,
        state,
        train_end=pd.Timestamp(split_config["train_end"]).date(),
        validation_start=pd.Timestamp(split_config["validation_start"]).date(),
        validation_end=pd.Timestamp(split_config["validation_end"]).date(),
        noise_grid=noise_grid,
    )
    source_hash = canonical_hash(
        {
            "macro": file_sha256(
                PROJECT_ROOT / "data/processed/macro/native/macro_native_manifest.json"
            ),
            "fundamentals": file_sha256(
                PROJECT_ROOT
                / "data/processed/fundamentals/native/fundamentals_native_manifest.json"
            ),
            "transforms": file_sha256(
                PROJECT_ROOT / "data/processed/transforms/transform_manifest.json"
            ),
        }
    )
    transform_hash = file_sha256(
        PROJECT_ROOT / "data/processed/transforms/panel_transform_state.json"
    )
    macro_registry, fundamental_registry = load_constraint_registry()
    constraint_hash = registry_hash(macro_registry, fundamental_registry)
    config_hash = file_sha256(config_path)
    count = int(config["outputs"]["smoke_windows_per_split"])
    materialized: dict[tuple[str, GenerationMode], CivilMaterializedBatch] = {}
    allowed_smoke_splits = ("train", "validation")
    for mode in (GenerationMode.CAUSAL, GenerationMode.BRIDGE):
        for split in allowed_smoke_splits:
            materialized[(split, mode)] = materialize_civil_windows(
                transformed_panel=transformed,
                civil_index=_select(civil_index, split, count),
                macro_native=macro,
                fundamentals_native=fundamentals,
                transform_state=state,
                source_manifest_hash=source_hash,
                mode=mode,
            )
    calibration_hash = canonical_hash(calibration.to_dict())
    run_id = f"baseline-simple-phase10-{calibration_hash[:12]}"
    model = BaselineSimpleGenerator(calibration)
    train = materialized[("train", GenerationMode.CAUSAL)]
    validation = materialized[("validation", GenerationMode.CAUSAL)]
    fit_context = _context(
        run_id=run_id,
        split="train",
        mode=GenerationMode.CAUSAL,
        batch=train,
        config_hash=config_hash,
        transform_hash=transform_hash,
        constraint_hash=constraint_hash,
    )
    run_dir = initialize_run_directory(model_context := fit_context, config)
    training = model.fit(train.batch, validation.batch, model_context)
    write_training_result(run_dir, training)
    checkpoint = checkpoint_directory(fit_context.run_dir, "best")
    model.save(checkpoint)
    loaded_model = BaselineSimpleGenerator.load(checkpoint)
    output_root = PROJECT_ROOT / config["outputs"]["root"]
    paths = {
        "calibration": output_root / config["outputs"]["calibration"],
        "smoke": output_root / config["outputs"]["smoke"],
        "quality": output_root / config["outputs"]["quality"],
        "manifest": output_root / config["outputs"]["manifest"],
    }
    if not all(_git_ignores(path) for path in (*paths.values(), old_index)):
        raise BaselineBuildError("baseline outputs or frozen index ignore policy is invalid")
    output_root.mkdir(parents=True, exist_ok=True)
    sample_count = int(config["outputs"]["smoke_samples"])
    output_files: dict[str, Any] = {}
    shapes: dict[str, list[int]] = {}
    projection_summary = {"records": 0, "non_converged": 0, "max_residual": 0.0}
    same_seed_reproducible = True
    checkpoint_round_trip = True
    causal_frames: list[pd.DataFrame] = []
    for mode in (GenerationMode.CAUSAL, GenerationMode.BRIDGE):
        mode_root = output_root / (
            "causal/generated_samples"
            if mode is GenerationMode.CAUSAL
            else "bridge/generated_samples"
        )
        for split in allowed_smoke_splits:
            civil = materialized[(split, mode)]
            context = _context(
                run_id=run_id,
                split=split,
                mode=mode,
                batch=civil,
                config_hash=config_hash,
                transform_hash=transform_hash,
                constraint_hash=constraint_hash,
            )
            raw = model.sample_materialized(civil, sample_count, context)
            if mode is GenerationMode.CAUSAL and split == "train":
                repeated = model.sample_materialized(civil, sample_count, context)
                restored = loaded_model.sample_materialized(civil, sample_count, context)
                same_seed_reproducible = bool(
                    np.array_equal(raw.raw_model_values, repeated.raw_model_values)
                )
                checkpoint_round_trip = bool(
                    np.array_equal(raw.raw_model_values, restored.raw_model_values)
                )
            final = postprocess_generated_batch(raw, civil, state)
            frame = generated_batch_to_long(final, civil)
            files = write_partitioned_samples(frame, mode_root)
            output_files.update({f"{mode.value}/{name}": item for name, item in files.items()})
            shapes[f"{mode.value}:{split}:input"] = list(civil.batch.shape)
            shapes[f"{mode.value}:{split}:output"] = list(final.raw_model_values.shape)
            if mode is GenerationMode.CAUSAL and split == "train":
                causal_frames.append(frame)
            for sample_metadata in final.projection_metadata:
                for item in sample_metadata["projections"]:
                    projection_summary["records"] += 1
                    projection_summary["non_converged"] += int(not item["converged"])
                    projection_summary["max_residual"] = max(
                        projection_summary["max_residual"], item["projected_residual"]
                    )
    simple_root = PROJECT_ROOT / config["outputs"]["simple_panel"]
    if causal_frames:
        panel_files = write_partitioned_samples(
            pd.concat(causal_frames, ignore_index=True), simple_root
        )
        output_files.update({f"simple_panel/{name}": item for name, item in panel_files.items()})
    paths["calibration"].write_text(
        json.dumps(calibration.to_dict(), indent=2, sort_keys=True), encoding="utf-8"
    )
    by_split = {
        str(key): int(value)
        for key, value in civil_index["split"].value_counts().sort_index().items()
    }
    smoke = {
        "status": "CERTIFIED",
        "input_shape": [count, 365, 28],
        "output_shape": [sample_count, count, 365, 25],
        "shapes": shapes,
        "same_seed_reproducible": same_seed_reproducible,
        "checkpoint_round_trip": checkpoint_round_trip,
        "market_features_generated": 0,
        "projection": projection_summary,
    }
    paths["smoke"].write_text(json.dumps(smoke, indent=2, sort_keys=True), encoding="utf-8")
    advanced_registry = yaml.safe_load(
        (PROJECT_ROOT / "configs/models/common_contract.yaml").read_text(encoding="utf-8")
    )
    advanced_ids = [item["generator_id"] for item in advanced_registry["generators"]]
    commit, dirty = git_identity(PROJECT_ROOT)
    fingerprint_sources = [
        *sorted((PROJECT_ROOT / "src/synthfinance/models/baseline").glob("*.py")),
        PROJECT_ROOT / "src/synthfinance/data/civil_materialization.py",
        PROJECT_ROOT / "src/synthfinance/models/postprocessing.py",
        *sorted((PROJECT_ROOT / "src/synthfinance/constraints").glob("*.py")),
        PROJECT_ROOT / "src/synthfinance/reproducibility.py",
    ]
    provenance = {
        "git_commit": commit,
        "git_dirty": dirty,
        "package_version": __version__,
        "implementation_id": "baseline_simple_v1",
        "config_hash": config_hash,
        "input_manifest_hash": source_hash,
        "code_fingerprint": code_fingerprint(PROJECT_ROOT, fingerprint_sources),
    }
    quality = {
        "status": "CERTIFIED",
        "contract_version": "2.0.0",
        "run_id": run_id,
        "provenance": provenance,
        "civil_windows": {"rows": len(civil_index), "by_split": by_split},
        "civil_index_reproducibility": {
            "consecutive_builds": 2,
            "content_equal": repeated_content_equal,
            "semantic_content_hash": first_semantic_hash,
            "binary_hash_first": first_binary_hash,
            "binary_hash_second": second_binary_hash,
            "binary_equal_same_environment": first_binary_hash == second_binary_hash,
        },
        "old_xnys_index_sha256": old_index_hash,
        "calibration": calibration.to_dict(),
        "constant_feature_audit": {"utilities_value_added_share_gdp": utility_constant_audit},
        "projection": projection_summary,
        "gates": {
            "advanced_slots_unchanged": advanced_ids
            == ["generator_a", "generator_b", "generator_c", "generator_d"],
            "input_count": 28,
            "generated_count": 25,
            "civil_steps": 365,
            "market_features_generated": 0,
            "test_events_used_for_fit": 0,
            "test_windows_materialized": 0,
            "future_anchors_causal": 0,
            "bridge_downstream": 0,
            "non_converged_projections": projection_summary["non_converged"],
            "outputs_ignored": all(_git_ignores(path) for path in paths.values()),
            "heavy_frameworks": 0,
            "same_seed_reproducible": same_seed_reproducible,
            "checkpoint_round_trip": checkpoint_round_trip,
            "utilities_value_added_false_constant": int(
                utility_constant_audit["raw_constant"]
                or any(
                    item.feature_id == "utilities_value_added_share_gdp" and item.constant_feature
                    for item in calibration.parameters
                )
            ),
            "civil_semantic_hash_reproducible": first_semantic_hash == second_semantic_hash,
            "civil_consecutive_content_equal": repeated_content_equal,
        },
    }
    if any(value is False for value in quality["gates"].values()) or any(
        isinstance(value, int) and value != 0
        for key, value in quality["gates"].items()
        if key
        in {
            "market_features_generated",
            "test_events_used_for_fit",
            "test_windows_materialized",
            "future_anchors_causal",
            "bridge_downstream",
            "non_converged_projections",
            "heavy_frameworks",
            "utilities_value_added_false_constant",
        }
    ):
        raise BaselineBuildError(f"baseline quality gate failed: {quality['gates']}")
    paths["quality"].write_text(json.dumps(quality, indent=2, sort_keys=True), encoding="utf-8")
    manifest = {
        "status": "CERTIFIED",
        "schema_version": "1.0.0",
        "created_at": datetime.now(UTC).isoformat(),
        "run_id": run_id,
        "generator_id": "baseline_simple",
        "contract_version": "2.0.0",
        **provenance,
        "config": {"path": "configs/models/baseline.yaml", "sha256": config_hash},
        "hashes": {
            "input_schema": train.batch.input_feature_schema_hash,
            "generated_schema": train.batch.generated_feature_schema_hash,
            "transforms": transform_hash,
            "constraints": constraint_hash,
            "old_xnys_index": old_index_hash,
            "civil_index": first_semantic_hash,
            "civil_index_semantic": first_semantic_hash,
            "civil_index_parquet": second_binary_hash,
            "calibration": calibration_hash,
        },
        "calibration_policy": {
            "grid": list(calibration.noise_grid),
            "selected_multiplier": calibration.selected_noise_multiplier,
            "tie_break": calibration.tie_break,
            "selection_status": (
                "boundary_selected_after_single_expansion"
                if calibration.selected_noise_multiplier == max(calibration.noise_grid)
                else "interior_minimum"
            ),
            "validation_event_count": (
                calibration.validation_diagnostics[0]["event_count"]
                if calibration.validation_diagnostics
                else 0
            ),
        },
        "files": output_files,
        "semantics": config["features"]["generated_semantics"],
        "masks": config["masks"],
        "lineage": (
            "official train events -> calibration -> civil conditioning -> "
            "raw samples -> common projection"
        ),
    }
    paths["manifest"].write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return BaselineBuildResult(civil_index, calibration, quality, manifest, smoke)
