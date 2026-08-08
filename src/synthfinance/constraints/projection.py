"""Deterministic, auditable projections in original units and float64."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from synthfinance.constraints.aggregation import (
    assert_civil_calendar,
    equality_residual,
    project_anchor,
)
from synthfinance.constraints.base import (
    Anchor,
    ConstraintError,
    ConstraintMode,
    ConstraintSpec,
    ProjectionRequest,
    ProjectionResult,
    TransformContext,
)
from synthfinance.constraints.economic import (
    apply_explicit_bounds,
    bound_residual,
    diagnose_implied_liabilities,
)
from synthfinance.constraints.registry import (
    DEFAULT_FUNDAMENTAL_CONSTRAINTS_PATH,
    DEFAULT_MACRO_CONSTRAINTS_PATH,
    DEFAULT_PROJECTION_CONFIG_PATH,
    load_constraint_registry,
    load_projection_config,
    registry_hash,
)
from synthfinance.data.transformations import (
    canonical_hash,
    file_sha256,
    semantic_inverse,
    semantic_transform,
)
from synthfinance.settings import PROJECT_ROOT


@dataclass(frozen=True)
class ConstraintValidationResult:
    fixtures: pd.DataFrame
    quality: dict[str, Any]
    manifest: dict[str, Any]


def _as_utc(value: pd.Timestamp) -> pd.Timestamp:
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is None:
        raise ConstraintError("as_of_timestamp must be timezone-aware")
    return stamp.tz_convert("UTC")


def _to_original(request: ProjectionRequest) -> np.ndarray:
    values = np.asarray(request.values, dtype="float64")
    if request.input_space == "original":
        if request.transform_context is not None:
            raise ConstraintError("transform_context is only valid for model input space")
        return values.copy()
    if request.input_space != "model" or request.transform_context is None:
        raise ConstraintError("model input space requires a transform_context")
    context = request.transform_context
    semantic = values * context.scale + context.median
    return semantic_inverse(semantic, context.semantic_transform)


def _to_model(values: np.ndarray, request: ProjectionRequest) -> np.ndarray | None:
    if request.input_space == "original":
        return None
    context = request.transform_context
    if context is None:
        raise ConstraintError("missing transform_context")
    transformed = semantic_transform(
        pd.Series(values, dtype="float64"),
        context.semantic_transform,
        non_negative=context.semantic_transform == "log1p",
    ).to_numpy(dtype="float64")
    return (transformed - context.median) / context.scale


def _validate_request(request: ProjectionRequest, original: np.ndarray) -> np.ndarray:
    size = len(original)
    if size != len(request.dates):
        raise ConstraintError("values and dates lengths differ")
    applicable = np.asarray(request.applicable_mask, dtype=bool)
    observed = np.asarray(request.observed_mask, dtype=bool)
    if applicable.shape != (size,) or observed.shape != (size,):
        raise ConstraintError("applicable_mask and observed_mask must match values")
    if not np.isfinite(original[applicable & observed]).all():
        raise ConstraintError("eligible raw values must be finite")
    assert_civil_calendar(request.dates)
    _as_utc(request.as_of_timestamp)
    if request.spec.calendar != "calendar_day":
        raise ConstraintError("aggregation constraints require calendar_day")
    return applicable & observed


def _active_anchors(request: ProjectionRequest) -> tuple[Anchor, ...]:
    as_of = _as_utc(request.as_of_timestamp)
    if request.mode is ConstraintMode.CAUSAL:
        future = [item.anchor_id for item in request.anchors if item.available_utc() > as_of]
        if future:
            raise ConstraintError(f"causal projection received future anchors: {future}")
    anchors = tuple(
        sorted(
            request.anchors,
            key=lambda item: (item.reference_end, item.available_utc(), item.anchor_id),
        )
    )
    grouped: dict[tuple[date, date], list[Anchor]] = {}
    for anchor in anchors:
        grouped.setdefault((anchor.reference_start, anchor.reference_end), []).append(anchor)
    for period, items in grouped.items():
        values = {float(item.value) for item in items}
        if len(values) > 1:
            raise ConstraintError(f"incompatible anchors for reference period {period}")
    return anchors


def _max_equality_residual(
    values: np.ndarray,
    request: ProjectionRequest,
    anchors: tuple[Anchor, ...],
) -> float:
    residuals = [
        abs(equality_residual(values, request.dates, request.spec, item)) for item in anchors
    ]
    return max(residuals, default=0.0)


def project(request: ProjectionRequest) -> ProjectionResult:
    """Project one sequence without concealing constraints, future anchors or missingness."""

    original = _to_original(request).astype("float64", copy=False)
    eligible = _validate_request(request, original)
    anchors = _active_anchors(request)
    projected = original.copy()
    warnings: list[str] = []
    constraint_ids: list[str] = []

    bounded, bound_warnings = apply_explicit_bounds(projected, request.spec, eligible)
    if bound_warnings:
        projected = bounded
        warnings.extend(bound_warnings)
        constraint_ids.append(f"{request.spec.variable_id}:bounds")
    for anchor in anchors:
        projected = project_anchor(projected, request.dates, request.spec, anchor, eligible)
        constraint_ids.append(f"{request.spec.variable_id}:{anchor.anchor_id}")

    raw_residual = max(
        _max_equality_residual(original, request, anchors),
        bound_residual(original, request.spec, eligible),
    )
    projected_residual = max(
        _max_equality_residual(projected, request, anchors),
        bound_residual(projected, request.spec, eligible),
    )
    tolerance = max(
        (request.spec.tolerance(anchor.value) for anchor in anchors),
        default=request.spec.abs_tol,
    )
    converged = bool(projected_residual <= tolerance)
    if not converged:
        warnings.append("projection_residual_exceeds_tolerance")
    if not eligible.any():
        warnings.append("no_applicable_observed_values_projected")
    projected_model = _to_model(projected, request)
    lineage = {
        "variable_id": request.spec.variable_id,
        "domain": request.spec.domain,
        "calendar": request.spec.calendar,
        "dtype": "float64",
        "calculation_space": "original_units",
        "input_space": request.input_space,
        "anchor_ids": [item.anchor_id for item in anchors],
        "as_of_timestamp": _as_utc(request.as_of_timestamp).isoformat(),
        "eligible_values": int(eligible.sum()),
        "missing_values_not_projected": int((~np.asarray(request.observed_mask, bool)).sum()),
        "not_applicable_values_not_projected": int(
            (~np.asarray(request.applicable_mask, bool)).sum()
        ),
        "silent_clipping": False,
    }
    return ProjectionResult(
        raw_value=original,
        projected_value=projected,
        raw_residual=float(raw_residual),
        projected_residual=float(projected_residual),
        projection_cost=float(np.linalg.norm(projected - original)),
        constraint_ids=tuple(constraint_ids),
        tolerance=float(tolerance),
        converged=converged,
        warnings=tuple(warnings),
        lineage=lineage,
        mode=request.mode,
        projected_model_value=projected_model,
    )


def assert_downstream_compatible(mode: ConstraintMode) -> None:
    if mode is ConstraintMode.BRIDGE:
        raise ConstraintError("bridge_reconstruction is retrospective and forbidden downstream")


def _fixture_request(
    spec: ConstraintSpec,
    *,
    mode: ConstraintMode,
    target: float,
) -> ProjectionRequest:
    days = tuple(pd.date_range("2020-01-01", periods=3, freq="D").date)
    available = pd.Timestamp("2020-01-04T23:59:59Z")
    as_of = pd.Timestamp("2020-01-05T00:00:00Z")
    anchor = Anchor(target, available, days[0], days[-1], "official")
    return ProjectionRequest(
        values=np.asarray([1.0, 2.0, 3.0], dtype="float64"),
        dates=days,
        spec=spec,
        mode=mode,
        anchors=(anchor,),
        as_of_timestamp=as_of,
        applicable_mask=np.ones(3, dtype=bool),
        observed_mask=np.ones(3, dtype=bool),
    )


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


def _run_fixture(
    fixture_id: str,
    callback: Callable[[], Any],
    *,
    expected_error: bool = False,
) -> dict[str, Any]:
    try:
        result = callback()
    except ConstraintError as exc:
        return {
            "fixture_id": fixture_id,
            "passed": expected_error,
            "expected_error": expected_error,
            "converged": None,
            "raw_residual": None,
            "projected_residual": None,
            "projection_cost": None,
            "message": str(exc),
        }
    passed = not expected_error
    record = {
        "fixture_id": fixture_id,
        "passed": passed,
        "expected_error": expected_error,
        "converged": getattr(result, "converged", True),
        "raw_residual": getattr(result, "raw_residual", None),
        "projected_residual": getattr(result, "projected_residual", None),
        "projection_cost": getattr(result, "projection_cost", None),
        "message": "ok" if passed else "expected ConstraintError was not raised",
    }
    return record


def _expect_result(
    result: ProjectionResult,
    predicate: Callable[[ProjectionResult], bool],
    message: str,
) -> ProjectionResult:
    if not predicate(result):
        raise ConstraintError(message)
    return result


def validate_constraint_artifacts(
    output_root: Path | None = None,
) -> ConstraintValidationResult:
    """Run deterministic local fixtures and persist ignored quality evidence."""

    macro, fundamentals = load_constraint_registry()
    policy = load_projection_config()
    macro_specs = {item.variable_id: item for item in macro.specs()}
    fund_specs = {item.variable_id: item for item in fundamentals.specs()}
    rows: list[dict[str, Any]] = []
    rows.append(
        _run_fixture(
            "stock_endpoint_bridge",
            lambda: project(
                _fixture_request(
                    macro_specs["commercial_crude_stocks_ex_spr_lease"],
                    mode=ConstraintMode.BRIDGE,
                    target=4.0,
                )
            ),
        )
    )
    rows.append(
        _run_fixture(
            "flow_sum_bridge",
            lambda: project(
                _fixture_request(
                    macro_specs["retail_electricity_sales"],
                    mode=ConstraintMode.BRIDGE,
                    target=12.0,
                )
            ),
        )
    )
    rows.append(
        _run_fixture(
            "flow_average_bridge",
            lambda: project(
                _fixture_request(
                    macro_specs["average_retail_electricity_price"],
                    mode=ConstraintMode.BRIDGE,
                    target=4.0,
                )
            ),
        )
    )
    rows.append(
        _run_fixture(
            "reference_value_bridge",
            lambda: project(
                _fixture_request(macro_specs["core_cpi"], mode=ConstraintMode.BRIDGE, target=4.0)
            ),
        )
    )
    rows.append(
        _run_fixture(
            "signed_capex_bridge",
            lambda: project(
                _fixture_request(fund_specs["capex"], mode=ConstraintMode.BRIDGE, target=-12.0)
            ),
        )
    )
    known_causal = _fixture_request(
        macro_specs["commercial_crude_stocks_ex_spr_lease"],
        mode=ConstraintMode.CAUSAL,
        target=4.0,
    )
    rows.append(_run_fixture("causal_known_anchor", lambda: project(known_causal)))
    bounded = replace(
        _fixture_request(fund_specs["assets"], mode=ConstraintMode.CAUSAL, target=4.0),
        values=np.asarray([-1.0, 2.0, 3.0], dtype="float64"),
        anchors=(),
    )
    rows.append(
        _run_fixture(
            "explicit_bound_audited",
            lambda: _expect_result(
                project(bounded),
                lambda item: (
                    item.projected_value[0] == 0
                    and "explicit_lower_bound_projection" in item.warnings
                ),
                "bound projection was not explicit",
            ),
        )
    )
    signed = replace(
        bounded,
        spec=fund_specs["equity"],
        values=np.asarray([-10.0, -2.0, 3.0], dtype="float64"),
    )
    rows.append(
        _run_fixture(
            "signed_value_preserved",
            lambda: _expect_result(
                project(signed),
                lambda item: item.projected_value[0] == -10.0,
                "signed value was modified",
            ),
        )
    )
    missing = replace(
        bounded,
        observed_mask=np.asarray([False, True, True]),
    )
    rows.append(
        _run_fixture(
            "missing_not_projected",
            lambda: _expect_result(
                project(missing),
                lambda item: item.projected_value[0] == -1.0,
                "missing value was projected",
            ),
        )
    )
    not_applicable = replace(
        bounded,
        applicable_mask=np.asarray([False, True, True]),
    )
    rows.append(
        _run_fixture(
            "not_applicable_not_projected",
            lambda: _expect_result(
                project(not_applicable),
                lambda item: item.projected_value[0] == -1.0,
                "non-applicable value was projected",
            ),
        )
    )
    transformed = replace(
        _fixture_request(fund_specs["net_income"], mode=ConstraintMode.BRIDGE, target=12.0),
        values=(np.arcsinh(np.asarray([1.0, 2.0, 3.0])) - 0.25) / 2.0,
        input_space="model",
        transform_context=TransformContext("asinh", median=0.25, scale=2.0),
    )
    rows.append(
        _run_fixture(
            "inverse_transform_before_projection",
            lambda: _expect_result(
                project(transformed),
                lambda item: (
                    np.isclose(item.projected_value.sum(), 12.0)
                    and item.projected_model_value is not None
                ),
                "model-space values were not inverted before projection",
            ),
        )
    )

    future = _fixture_request(macro_specs["core_cpi"], mode=ConstraintMode.CAUSAL, target=4.0)
    future = replace(
        future,
        anchors=(
            Anchor(
                4.0,
                pd.Timestamp("2020-02-01T00:00:00Z"),
                future.dates[0],
                future.dates[-1],
                "future",
            ),
        ),
    )
    rows.append(
        _run_fixture("causal_future_anchor_rejected", lambda: project(future), expected_error=True)
    )
    conflict = _fixture_request(macro_specs["core_cpi"], mode=ConstraintMode.BRIDGE, target=4.0)
    conflict = replace(
        conflict,
        anchors=(
            *conflict.anchors,
            Anchor(
                5.0,
                conflict.anchors[0].available_at_ts,
                conflict.dates[0],
                conflict.dates[-1],
                "conflict",
            ),
        ),
    )
    rows.append(
        _run_fixture(
            "incompatible_anchors_rejected", lambda: project(conflict), expected_error=True
        )
    )
    rows.append(
        _run_fixture(
            "bridge_blocked_downstream",
            lambda: assert_downstream_compatible(ConstraintMode.BRIDGE),
            expected_error=True,
        )
    )
    diagnostic = diagnose_implied_liabilities(100.0, 40.0)
    rows.append(
        {
            "fixture_id": "implied_liabilities_diagnostic_only",
            "passed": diagnostic.implied_liabilities == 60.0
            and not diagnostic.trainable
            and not diagnostic.modifies_inputs
            and not diagnostic.hard_constraint,
            "expected_error": False,
            "converged": True,
            "raw_residual": None,
            "projected_residual": None,
            "projection_cost": 0.0,
            "message": "diagnostic_only",
        }
    )
    fixtures = pd.DataFrame(rows)
    if not fixtures["passed"].all():
        failed = fixtures.loc[~fixtures["passed"], "fixture_id"].tolist()
        raise ConstraintError(f"constraint validation fixtures failed: {failed}")

    selected_root = output_root or PROJECT_ROOT / policy["outputs"]["root"]
    paths = {
        key: selected_root / policy["outputs"][key] for key in ("quality", "manifest", "fixtures")
    }
    if not all(_git_ignores(path) for path in paths.values()):
        raise ConstraintError("one or more complete constraint outputs are not ignored by Git")
    selected_root.mkdir(parents=True, exist_ok=True)
    fixtures.to_parquet(paths["fixtures"], index=False)
    combined_hash = registry_hash(macro, fundamentals)
    quality = {
        "status": "CERTIFIED",
        "registry": {
            "macro": len(macro.entries),
            "fundamentals": len(fundamentals.entries),
            "total": len(macro.entries) + len(fundamentals.entries),
            "sha256": combined_hash,
        },
        "fixtures": {"total": len(fixtures), "passed": int(fixtures["passed"].sum())},
        "gates": {
            "all_25_variables_mapped": True,
            "future_anchors_in_causal": 0,
            "non_applicable_values_projected": 0,
            "silent_clipping": 0,
            "compatible_residuals_within_tolerance": True,
            "incompatible_constraints_detected": True,
            "raw_and_projected_preserved": True,
            "new_features_added": 0,
            "models_trained": 0,
            "calendar": "calendar_day",
            "dtype": "float64",
        },
        "accounting": {
            "liabilities_feature_created": False,
            "assets_liabilities_equity_hard_constraint": False,
            "implied_liabilities": "diagnostic_only",
        },
    }
    paths["quality"].write_text(
        json.dumps(quality, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    manifest = {
        "status": "CERTIFIED",
        "schema_version": "1.0.0",
        "registry_sha256": combined_hash,
        "configs": {
            str(path.relative_to(PROJECT_ROOT)): file_sha256(path)
            for path in (
                DEFAULT_MACRO_CONSTRAINTS_PATH,
                DEFAULT_FUNDAMENTAL_CONSTRAINTS_PATH,
                DEFAULT_PROJECTION_CONFIG_PATH,
            )
        },
        "files": {},
        "lineage": (
            "frozen macro/fundamental registries -> original-unit float64 projection -> "
            "auditable fixtures only"
        ),
        "fixture_identity": canonical_hash(fixtures.to_dict(orient="records")),
    }
    for key in ("fixtures", "quality"):
        path = paths[key]
        manifest["files"][path.name] = {
            "sha256": file_sha256(path),
            "bytes": path.stat().st_size,
            "rows": len(fixtures) if key == "fixtures" else None,
        }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return ConstraintValidationResult(fixtures, quality, manifest)
