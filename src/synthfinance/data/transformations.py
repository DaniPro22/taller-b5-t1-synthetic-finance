"""Train-only reversible transformations for the Phase 7 common panel."""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from synthfinance.settings import PROJECT_ROOT


class TransformBuildError(RuntimeError):
    """Raised when the frozen transformation contract cannot be satisfied."""


@dataclass(frozen=True)
class RobustScaleState:
    median: float
    q1: float
    q3: float
    iqr: float
    scale: float
    fallback: str
    constant_feature: bool
    train_observations: int


@dataclass(frozen=True)
class TransformBuildResult:
    panel: pd.DataFrame
    state: dict[str, Any]
    quality: dict[str, Any]
    manifest: dict[str, Any]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_hash(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(encoded).hexdigest()


def absolute_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def load_transform_config(path: Path) -> dict[str, Any]:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("status") != "frozen":
        raise TransformBuildError("panel transformation configuration must be frozen")
    if len(payload.get("macro", [])) != 15 or len(payload.get("fundamentals", [])) != 10:
        raise TransformBuildError(
            "frozen registry must contain 15 macro and 10 fundamental features"
        )
    return payload


def semantic_transform(values: pd.Series, method: str, non_negative: bool = False) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce").astype("float64")
    if non_negative and (numeric.dropna() < 0).any():
        raise TransformBuildError("a feature declared non-negative contains negative values")
    if method == "identity":
        return numeric
    if method == "log1p":
        return np.log1p(numeric)
    if method == "asinh":
        return np.arcsinh(numeric)
    raise TransformBuildError(f"unsupported semantic transformation: {method}")


def semantic_inverse(values: pd.Series | np.ndarray, method: str) -> np.ndarray:
    array = np.asarray(values, dtype="float64")
    if method == "identity":
        return array
    if method == "log1p":
        return np.expm1(array)
    if method == "asinh":
        return np.sinh(array)
    raise TransformBuildError(f"unsupported inverse transformation: {method}")


def fit_robust_scale(values: pd.Series, mad_scale: float = 1.4826) -> RobustScaleState:
    clean = pd.to_numeric(values, errors="coerce").dropna().astype("float64")
    if clean.empty:
        raise TransformBuildError("cannot fit a train-only scaler without train observations")
    median = float(clean.median())
    q1 = float(clean.quantile(0.25))
    q3 = float(clean.quantile(0.75))
    iqr = q3 - q1
    fallback = "iqr"
    constant = False
    scale = iqr
    if not np.isfinite(scale) or scale <= 0:
        mad = float((clean - median).abs().median())
        scale = mad_scale * mad
        fallback = "scaled_mad"
    if not np.isfinite(scale) or scale <= 0:
        unique = clean.drop_duplicates().sort_values(ignore_index=True)
        if len(unique) > 1:
            scale = float(unique.quantile(0.75) - unique.quantile(0.25))
            fallback = "unique_value_iqr"
        else:
            scale = 1.0
            fallback = "unit_constant"
            constant = True
    return RobustScaleState(
        median=median,
        q1=q1,
        q3=q3,
        iqr=iqr,
        scale=float(scale),
        fallback=fallback,
        constant_feature=constant,
        train_observations=len(clean),
    )


def robust_scale(values: pd.Series, state: RobustScaleState) -> pd.Series:
    return (pd.to_numeric(values, errors="coerce") - state.median) / state.scale


def robust_inverse(values: pd.Series | np.ndarray, state: RobustScaleState) -> np.ndarray:
    return np.asarray(values, dtype="float64") * state.scale + state.median


def _scale_record(
    *,
    scope: str,
    feature_id: str,
    transform: str,
    state: RobustScaleState,
    ticker: str | None = None,
) -> dict[str, Any]:
    return {
        "scope": scope,
        "ticker": ticker,
        "feature_id": feature_id,
        "semantic_transform": transform,
        **state.__dict__,
    }


def _derive_market_returns(panel: pd.DataFrame) -> dict[str, pd.Series]:
    source_map = {
        "own_log_return": panel["price__adjClose"],
        "spy_log_return": panel["benchmark_spy__adjClose"],
        "sector_etf_log_return": pd.Series(
            np.where(
                panel["sector"].eq("Energy"),
                panel["benchmark_xle__adjClose"],
                panel["benchmark_xlu__adjClose"],
            ),
            index=panel.index,
            dtype="float64",
        ),
    }
    grouping = [panel["ticker"], panel["split"]]
    returns: dict[str, pd.Series] = {}
    for feature_id, prices in source_map.items():
        numeric = pd.to_numeric(prices, errors="coerce")
        invalid = numeric.notna() & ((numeric <= 0) | ~np.isfinite(numeric))
        if invalid.any():
            raise TransformBuildError(
                f"{feature_id} source contains non-positive or non-finite prices"
            )
        returns[feature_id] = np.log(numeric).groupby(grouping, sort=False).diff()
    return returns


def transform_panel(
    panel: pd.DataFrame,
    column_dictionary: dict[str, Any],
    config: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, Any], dict[str, Any]]:
    """Transform a Phase 6 panel while fitting every parameter only on train."""

    required = {"ticker", "cik", "sector", "split", "decision_date", "decision_timestamp"}
    if missing := sorted(required - set(panel)):
        raise TransformBuildError(f"source panel is missing required columns: {missing}")
    dictionary_rows = column_dictionary.get("columns")
    if not isinstance(dictionary_rows, list):
        raise TransformBuildError("column dictionary does not contain a columns list")
    roles = {row["column"]: row.get("role") for row in dictionary_rows}
    labels = [column for column, role in roles.items() if role == "label" and column in panel]
    identifiers = [
        column for column, role in roles.items() if role == "identifier" and column in panel
    ]
    output = panel[list(dict.fromkeys(identifiers + labels))].copy()
    train_mask = panel["split"].eq("train")
    neutral = float(config["missing"]["neutral_value"])
    mad_scale = float(config["scaling"]["mad_scale"])
    roundtrip_rtol = float(config["scaling"].get("roundtrip_relative_tolerance", 5.0e-6))
    roundtrip_atol = float(config["scaling"].get("roundtrip_absolute_tolerance", 1.0e-5))
    parameters: list[dict[str, Any]] = []
    model_values: list[str] = []
    model_masks: list[str] = []
    copied_context: list[str] = []
    roundtrip_max_absolute: dict[str, Any] | None = None
    roundtrip_max_relative: dict[str, Any] | None = None
    roundtrip_max_tolerance_ratio: dict[str, Any] | None = None

    def audit_persisted_roundtrip(
        *,
        family: str,
        feature_id: str,
        row_index: pd.Index,
        original: np.ndarray,
        persisted_scaled: pd.Series,
        scaler: RobustScaleState,
        semantic_method: str,
        ticker: str | None = None,
    ) -> None:
        nonlocal roundtrip_max_absolute, roundtrip_max_relative, roundtrip_max_tolerance_ratio
        restored_semantic = robust_inverse(persisted_scaled, scaler)
        restored = (
            restored_semantic
            if semantic_method == "log_return"
            else semantic_inverse(restored_semantic, semantic_method)
        )
        absolute = np.abs(restored - original)
        relative = np.divide(
            absolute,
            np.abs(original),
            out=np.full_like(absolute, np.nan),
            where=np.abs(original) > 0,
        )
        tolerance_ratio = absolute / (roundtrip_atol + roundtrip_rtol * np.abs(original))
        for metric, errors in (
            ("absolute", absolute),
            ("relative", relative),
            ("tolerance_ratio", tolerance_ratio),
        ):
            if not len(errors):
                continue
            position = int(np.nanargmax(errors))
            source_index = int(row_index[position])
            record = {
                "metric": metric,
                "error": float(errors[position]),
                "absolute_error": float(absolute[position]),
                "relative_error": (
                    float(relative[position]) if np.isfinite(relative[position]) else None
                ),
                "tolerance_ratio": float(tolerance_ratio[position]),
                "family": family,
                "ticker": ticker or str(panel.loc[source_index, "ticker"]),
                "cik": str(panel.loc[source_index, "cik"]),
                "feature_id": feature_id,
                "source_row": source_index,
                "split": str(panel.loc[source_index, "split"]),
                "decision_date": str(panel.loc[source_index, "decision_date"]),
                "original_value": float(original[position]),
                "restored_value": float(restored[position]),
                "persisted_scaled_value": float(persisted_scaled.iloc[position]),
                "persisted_dtype": str(persisted_scaled.dtype),
            }
            if metric == "absolute" and (
                roundtrip_max_absolute is None or record["error"] > roundtrip_max_absolute["error"]
            ):
                roundtrip_max_absolute = record
            if metric == "relative" and (
                roundtrip_max_relative is None or record["error"] > roundtrip_max_relative["error"]
            ):
                roundtrip_max_relative = record
            if metric == "tolerance_ratio" and (
                roundtrip_max_tolerance_ratio is None
                or record["error"] > roundtrip_max_tolerance_ratio["error"]
            ):
                roundtrip_max_tolerance_ratio = record

    def require_feature_role(column: str) -> None:
        if roles.get(column) != config["role_policy"]["source_trainable_role"]:
            raise TransformBuildError(
                f"{column} is not authorised by the Phase 6 column dictionary"
            )

    for spec in config["macro"]:
        feature_id = spec["series_id"]
        source = f"macro_{feature_id}__value"
        observed = f"macro_{feature_id}__observed_mask"
        applicable = f"macro_{feature_id}__applicable_mask"
        for column in (source, observed, applicable):
            require_feature_role(column)
        valid = panel[observed].eq(1) & panel[applicable].eq(1)
        transformed = semantic_transform(
            panel[source].where(valid), spec["transform"], bool(spec["non_negative"])
        )
        scaler = fit_robust_scale(transformed[train_mask & valid], mad_scale)
        target = f"macro_{feature_id}__scaled"
        scaled = robust_scale(transformed, scaler)
        persisted = scaled.where(valid, neutral).fillna(neutral).astype("float32")
        output[target] = persisted
        parameters.append(
            _scale_record(
                scope="macro_feature",
                feature_id=feature_id,
                transform=spec["transform"],
                state=scaler,
            )
        )
        original = pd.to_numeric(panel.loc[valid, source], errors="coerce").to_numpy()
        audit_persisted_roundtrip(
            family="macro",
            feature_id=feature_id,
            row_index=panel.index[valid],
            original=original,
            persisted_scaled=persisted[valid],
            scaler=scaler,
            semantic_method=spec["transform"],
        )
        model_values.append(target)

    for spec in config["fundamentals"]:
        feature_id = spec["feature_id"]
        source = f"fundamental_{feature_id}__value"
        observed = f"fundamental_{feature_id}__observed_mask"
        applicable = f"fundamental_{feature_id}__applicable_mask"
        for column in (source, observed, applicable):
            require_feature_role(column)
        valid = panel[observed].eq(1) & panel[applicable].eq(1)
        transformed = semantic_transform(
            panel[source].where(valid), spec["transform"], bool(spec["non_negative"])
        )
        target = f"fundamental_{feature_id}__scaled"
        output[target] = pd.Series(
            np.full(len(output), neutral, dtype="float32"), index=output.index
        )
        for ticker in sorted(panel["ticker"].unique()):
            ticker_mask = panel["ticker"].eq(ticker)
            scaler = fit_robust_scale(transformed[train_mask & valid & ticker_mask], mad_scale)
            subset = valid & ticker_mask
            scaled = robust_scale(transformed[subset], scaler)
            persisted = scaled.astype("float32")
            output.loc[subset, target] = persisted
            parameters.append(
                _scale_record(
                    scope="ticker_fundamental_feature",
                    ticker=str(ticker),
                    feature_id=feature_id,
                    transform=spec["transform"],
                    state=scaler,
                )
            )
            original = pd.to_numeric(panel.loc[subset, source], errors="coerce").to_numpy()
            audit_persisted_roundtrip(
                family="fundamental",
                feature_id=feature_id,
                ticker=str(ticker),
                row_index=panel.index[subset],
                original=original,
                persisted_scaled=persisted,
                scaler=scaler,
                semantic_method=spec["transform"],
            )
        model_values.append(target)

    market_returns = _derive_market_returns(panel)
    for feature_id, values in market_returns.items():
        observed = values.notna()
        scaler = fit_robust_scale(values[train_mask & observed], mad_scale)
        target = f"market_{feature_id}__scaled"
        mask_column = f"market_{feature_id}__observed_mask"
        persisted = (
            robust_scale(values, scaler).where(observed, neutral).fillna(neutral).astype("float32")
        )
        output[target] = persisted
        output[mask_column] = observed.astype("int8")
        parameters.append(
            _scale_record(
                scope="market_feature",
                feature_id=feature_id,
                transform="log_return",
                state=scaler,
            )
        )
        audit_persisted_roundtrip(
            family="market",
            feature_id=feature_id,
            row_index=panel.index[observed],
            original=values[observed].to_numpy(),
            persisted_scaled=persisted[observed],
            scaler=scaler,
            semantic_method="log_return",
        )
        model_values.append(target)
        model_masks.append(mask_column)

    allowed_suffixes = (
        "__observed_mask",
        "__applicable_mask",
        "__staleness_calendar_days",
        "__release_flag",
        "__filing_flag",
    )
    context_data: dict[str, pd.Series] = {}
    for column, role in roles.items():
        if role != "feature" or column not in panel or not column.endswith(allowed_suffixes):
            continue
        numeric = pd.to_numeric(panel[column], errors="coerce").fillna(0)
        context_data[column] = numeric.astype("float32" if "staleness" in column else "int8")
        copied_context.append(column)
        if column.endswith(("__observed_mask", "__applicable_mask")):
            model_masks.append(column)
    if context_data:
        output = pd.concat([output, pd.DataFrame(context_data, index=output.index)], axis=1)

    parameter_hash = canonical_hash(parameters)
    model_input_columns = model_values + sorted(set(model_masks + copied_context))
    state = {
        "schema_version": "1.0.0",
        "fit_split": "train",
        "scaling": "median_iqr_train_only",
        "parameters": parameters,
        "parameter_hash": parameter_hash,
        "model_value_columns": model_values,
        "model_context_columns": sorted(set(model_masks + copied_context)),
        "model_input_columns": model_input_columns,
        "label_columns": labels,
        "inverse_supported": True,
        "persisted_value_dtype": "float32",
    }
    missing_by_feature_split: list[dict[str, Any]] = []
    for feature in model_values:
        mask_name = feature.replace("__scaled", "__observed_mask")
        if mask_name not in output:
            continue
        for split, group in output.groupby("split", observed=True):
            missing_by_feature_split.append(
                {
                    "feature": feature,
                    "split": str(split),
                    "rows": len(group),
                    "missing": int(group[mask_name].eq(0).sum()),
                }
            )
    quality = {
        "status": "CERTIFIED",
        "rows": len(output),
        "columns": len(output.columns),
        "features_transformed": len(model_values),
        "train_only_parameters": len(parameters),
        "target_invalid_rows_preserved": int(output["target_is_valid"].eq(False).sum()),
        "model_value_columns": model_values,
        "model_context_columns": sorted(set(model_masks + copied_context)),
        "constant_features": [
            {"ticker": row["ticker"], "feature_id": row["feature_id"]}
            for row in parameters
            if row["constant_feature"]
        ],
        "roundtrip": {
            "persisted_dtype": "float32",
            "relative_tolerance": float(
                config["scaling"].get("roundtrip_relative_tolerance", 5.0e-6)
            ),
            "absolute_tolerance": float(
                config["scaling"].get("roundtrip_absolute_tolerance", 1.0e-5)
            ),
            "max_absolute": roundtrip_max_absolute,
            "max_relative": roundtrip_max_relative,
            "max_tolerance_ratio": roundtrip_max_tolerance_ratio,
        },
        "missing_by_feature_split": missing_by_feature_split,
        "gates": {
            "fit_split_is_train": True,
            "labels_unchanged": all(output[column].equals(panel[column]) for column in labels),
            "raw_and_adjusted_price_levels_trainable": False,
            "targets_in_model_inputs": any("target" in column for column in model_input_columns),
            "neutral_missing_values": all(
                (
                    output[feature].eq(neutral)
                    | output[feature.replace("__scaled", "__observed_mask")].eq(1)
                ).all()
                for feature in model_values
                if feature.replace("__scaled", "__observed_mask") in output
            ),
            "roundtrip_relative_tolerance": bool(
                roundtrip_max_tolerance_ratio and roundtrip_max_tolerance_ratio["error"] <= 1.0
            ),
        },
    }
    if quality["gates"]["targets_in_model_inputs"]:
        quality["status"] = "FAILED"
        raise TransformBuildError("a target entered the model input registry")
    if not quality["gates"]["roundtrip_relative_tolerance"]:
        quality["status"] = "FAILED"
        raise TransformBuildError("persisted float32 round-trip exceeds configured tolerance")
    return output, state, quality


def _git_ignores(path: Path) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", str(path)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0


def build_transformed_panel_artifacts(config_path: Path) -> TransformBuildResult:
    config = load_transform_config(config_path)
    panel_path = absolute_path(config["input_panel"])
    dictionary_path = absolute_path(config["input_dictionary"])
    manifest_path = absolute_path(config["input_manifest"])
    for path in (panel_path, dictionary_path, manifest_path):
        if not path.is_file():
            raise TransformBuildError(f"certified Phase 6 input does not exist: {path.name}")
    source_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if source_manifest.get("status") != "CERTIFIED":
        raise TransformBuildError("Phase 6 input manifest is not CERTIFIED")
    panel_hash = file_sha256(panel_path)
    certified = source_manifest.get("files", {}).get(panel_path.name, {}).get("sha256")
    if certified and certified != panel_hash:
        raise TransformBuildError("Phase 6 panel hash differs from its certified manifest")
    panel = pd.read_parquet(panel_path)
    dictionary = json.loads(dictionary_path.read_text(encoding="utf-8"))
    transformed, state, quality = transform_panel(panel, dictionary, config)
    output_root = absolute_path(config["outputs"]["root"])
    paths = {
        key: output_root / config["outputs"][key]
        for key in ("state", "panel", "quality", "manifest")
    }
    if not all(_git_ignores(path) for path in paths.values()):
        raise TransformBuildError(
            "one or more complete transformation outputs are not ignored by Git"
        )
    output_root.mkdir(parents=True, exist_ok=True)
    paths["panel"].write_bytes(b"")
    transformed.to_parquet(paths["panel"], index=False)
    state.update(
        {
            "input_panel_sha256": panel_hash,
            "input_dictionary_sha256": file_sha256(dictionary_path),
            "config_sha256": file_sha256(config_path),
        }
    )
    paths["state"].write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    quality["output_ignored"] = True
    paths["quality"].write_text(json.dumps(quality, indent=2, sort_keys=True), encoding="utf-8")
    manifest = {
        "status": "CERTIFIED",
        "schema_version": "1.0.0",
        "input": {"path": config["input_panel"], "sha256": panel_hash},
        "config": {
            "path": str(config_path.relative_to(PROJECT_ROOT)),
            "sha256": file_sha256(config_path),
        },
        "files": {},
        "lineage": "Phase 6 certified panel -> semantic transform -> train-only robust scale",
    }
    for key in ("state", "panel", "quality"):
        path = paths[key]
        manifest["files"][path.name] = {
            "sha256": file_sha256(path),
            "bytes": path.stat().st_size,
            "rows": len(transformed) if key == "panel" else None,
        }
    paths["manifest"].write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return TransformBuildResult(transformed, state, quality, manifest)
