"""Train-only calibration from deduplicated official macro and filing events."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from synthfinance.constraints.base import ConstraintSpec, ConstraintType
from synthfinance.constraints.registry import load_constraint_registry
from synthfinance.data.transformations import semantic_transform


@dataclass(frozen=True)
class FeatureCalibration:
    key: str
    feature_id: str
    domain: str
    scope: str
    drift: float
    innovation_scale: float
    profile_level: float
    event_count: int
    fallback: str
    constant_feature: bool
    scale_fallback: str = "scaled_mad"


@dataclass(frozen=True)
class CalibrationResult:
    parameters: tuple[FeatureCalibration, ...]
    noise_grid: tuple[float, ...]
    validation_scores: tuple[float, ...]
    selected_noise_multiplier: float
    criterion: str
    train_event_count: int
    validation_event_count: int
    deduplicated_event_count: int
    warnings: tuple[str, ...]
    validation_diagnostics: tuple[dict[str, Any], ...] = ()
    tie_break: str = "lowest_multiplier"

    def to_dict(self) -> dict[str, Any]:
        return {
            "parameters": [asdict(item) for item in self.parameters],
            "noise_grid": list(self.noise_grid),
            "validation_scores": list(self.validation_scores),
            "selected_noise_multiplier": self.selected_noise_multiplier,
            "criterion": self.criterion,
            "train_event_count": self.train_event_count,
            "validation_event_count": self.validation_event_count,
            "deduplicated_event_count": self.deduplicated_event_count,
            "warnings": list(self.warnings),
            "validation_diagnostics": list(self.validation_diagnostics),
            "tie_break": self.tie_break,
        }


def _state_map(state: dict[str, Any]) -> dict[tuple[str | None, str], dict[str, Any]]:
    return {(item.get("ticker"), item["feature_id"]): item for item in state["parameters"]}


def _to_model(values: pd.Series, state: dict[str, Any]) -> np.ndarray:
    transformed = semantic_transform(
        values,
        state["semantic_transform"],
        non_negative=state["semantic_transform"] == "log1p",
    ).to_numpy("float64")
    return (transformed - float(state["median"])) / float(state["scale"])


def _robust_stats(values: np.ndarray) -> tuple[float, float, bool, str]:
    clean = values[np.isfinite(values)]
    if not len(clean):
        return 0.0, 0.0, True, "no_finite_observations"
    center = float(np.median(clean))
    scale = float(1.4826 * np.median(np.abs(clean - center)))
    if np.isfinite(scale) and scale > 1.0e-12:
        return center, scale, False, "scaled_mad"
    residuals = np.abs(clean - center)
    nonzero = residuals[residuals > 1.0e-12]
    if len(nonzero):
        fallback_scale = float(1.4826 * np.median(nonzero))
        if np.isfinite(fallback_scale) and fallback_scale > 1.0e-12:
            return center, fallback_scale, False, "nonzero_residual_mad"
    return center, 0.0, True, "constant_zero_dispersion"


def _event_frame(
    macro: pd.DataFrame,
    fundamentals: pd.DataFrame,
    specs: dict[str, ConstraintSpec],
    state: dict[str, Any],
) -> pd.DataFrame:
    states = _state_map(state)
    rows: list[dict[str, Any]] = []
    macro_keys = ["series_id", "reference_start", "reference_end", "available_at_ts", "raw_hash"]
    macro_unique = macro.drop_duplicates(macro_keys).copy()
    for row in macro_unique.itertuples(index=False):
        spec = specs[str(row.series_id)]
        period_start = pd.Timestamp(row.reference_start).date()
        period_end = pd.Timestamp(row.reference_end).date()
        days = max(1, (period_end - period_start).days + 1)
        original = (
            float(row.value) / days
            if spec.constraint_type is ConstraintType.FLOW_SUM
            else float(row.value)
        )
        model = float(_to_model(pd.Series([original]), states[(None, str(row.series_id))])[0])
        rows.append(
            {
                "event_id": "macro:" + ":".join(str(getattr(row, key)) for key in macro_keys),
                "feature_id": str(row.series_id),
                "domain": "macro",
                "ticker": None,
                "sector": str(row.sector_scope),
                "period_start": period_start,
                "period_end": period_end,
                "available_at_ts": pd.Timestamp(row.available_at_ts),
                "model_value": model,
                "constraint_type": spec.constraint_type.value,
            }
        )
    fund_keys = [
        "ticker",
        "cik",
        "feature_id",
        "period_end",
        "available_at_ts",
        "accession_number",
        "version_number",
    ]
    fund_unique = fundamentals.drop_duplicates(fund_keys).copy()
    for row in fund_unique.itertuples(index=False):
        feature_id = str(row.feature_id)
        spec = specs[feature_id]
        period_end = pd.Timestamp(row.period_end).date()
        period_start = (
            pd.Timestamp(row.period_start).date() if not pd.isna(row.period_start) else period_end
        )
        days = max(1, (period_end - period_start).days + 1)
        original = (
            float(row.value) / days
            if spec.constraint_type is ConstraintType.FLOW_SUM
            else float(row.value)
        )
        model = float(_to_model(pd.Series([original]), states[(str(row.ticker), feature_id)])[0])
        rows.append(
            {
                "event_id": "fund:" + ":".join(str(getattr(row, key)) for key in fund_keys),
                "feature_id": feature_id,
                "domain": "fundamentals",
                "ticker": str(row.ticker),
                "sector": str(row.sector),
                "period_start": period_start,
                "period_end": period_end,
                "available_at_ts": pd.Timestamp(row.available_at_ts),
                "model_value": model,
                "constraint_type": spec.constraint_type.value,
            }
        )
    frame = pd.DataFrame(rows)
    frame["available_at_ts"] = pd.to_datetime(frame["available_at_ts"], utc=True)
    return frame.sort_values(["domain", "feature_id", "ticker", "period_end"], kind="stable")


def _calibrate_group(group: pd.DataFrame, key: str, fallback: str) -> FeatureCalibration:
    group = group.sort_values(["period_end", "available_at_ts"], kind="stable")
    values = group["model_value"].to_numpy("float64")
    ordinals = np.asarray([item.toordinal() for item in group["period_end"]], dtype="float64")
    changes = np.diff(values)
    elapsed = np.diff(ordinals)
    slopes = np.divide(changes, elapsed, out=np.zeros_like(changes), where=elapsed > 0)
    drift, innovation, constant, scale_fallback = _robust_stats(slopes)
    return FeatureCalibration(
        key=key,
        feature_id=str(group.iloc[0]["feature_id"]),
        domain=str(group.iloc[0]["domain"]),
        scope=key.split(":", 1)[0],
        drift=drift,
        innovation_scale=innovation,
        profile_level=float(np.median(values)) if len(values) else 0.0,
        event_count=len(group),
        fallback=fallback,
        constant_feature=constant,
        scale_fallback=scale_fallback,
    )


def _calibrate_fallback(group: pd.DataFrame, key: str, fallback: str) -> FeatureCalibration:
    """Pool within-ticker changes without differencing unrelated companies."""
    slopes: list[np.ndarray] = []
    for _, ticker_group in group.groupby("ticker", sort=True):
        ordered = ticker_group.sort_values(["period_end", "available_at_ts"], kind="stable")
        values = ordered["model_value"].to_numpy("float64")
        ordinals = np.asarray([item.toordinal() for item in ordered["period_end"]], dtype="float64")
        changes = np.diff(values)
        elapsed = np.diff(ordinals)
        valid = elapsed > 0
        if valid.any():
            slopes.append(changes[valid] / elapsed[valid])
    pooled = np.concatenate(slopes) if slopes else np.asarray([], dtype="float64")
    drift, innovation, constant, scale_fallback = _robust_stats(pooled)
    return FeatureCalibration(
        key=key,
        feature_id=str(group.iloc[0]["feature_id"]),
        domain=str(group.iloc[0]["domain"]),
        scope=key.split(":", 1)[0],
        drift=drift,
        innovation_scale=innovation,
        profile_level=float(np.median(group["model_value"].to_numpy("float64"))),
        event_count=len(group),
        fallback=fallback,
        constant_feature=constant,
        scale_fallback=scale_fallback,
    )


def calibrate_official_events(
    macro: pd.DataFrame,
    fundamentals: pd.DataFrame,
    transform_state: dict[str, Any],
    *,
    train_end: date,
    validation_start: date,
    validation_end: date,
    noise_grid: tuple[float, ...],
) -> CalibrationResult:
    macro_registry, fund_registry = load_constraint_registry()
    specs = {item.variable_id: item for item in (*macro_registry.specs(), *fund_registry.specs())}
    events = _event_frame(macro, fundamentals, specs, transform_state)
    train = events.loc[events["available_at_ts"].dt.date.le(train_end)].copy()
    validation = events.loc[
        events["available_at_ts"].dt.date.between(validation_start, validation_end)
    ].copy()
    parameters: list[FeatureCalibration] = []
    # Macro is calibrated once per feature.
    for feature_id, group in train.loc[train["domain"].eq("macro")].groupby("feature_id"):
        parameters.append(_calibrate_group(group, f"macro:{feature_id}", "feature"))
    fund_train = train.loc[train["domain"].eq("fundamentals")]
    for (ticker, feature_id), group in fund_train.groupby(["ticker", "feature_id"]):
        parameters.append(_calibrate_group(group, f"ticker:{ticker}:{feature_id}", "ticker"))
    for (sector, feature_id), group in fund_train.groupby(["sector", "feature_id"]):
        parameters.append(_calibrate_fallback(group, f"sector:{sector}:{feature_id}", "sector"))
    for feature_id, group in fund_train.groupby("feature_id"):
        parameters.append(_calibrate_fallback(group, f"global:{feature_id}", "global"))
    lookup = {item.key: item for item in parameters}
    standardized_errors: list[dict[str, Any]] = []
    combined = pd.concat([train, validation]).sort_values(
        ["domain", "feature_id", "ticker", "period_end"], kind="stable"
    )
    for row in validation.itertuples(index=False):
        history = combined.loc[
            combined["feature_id"].eq(row.feature_id)
            & combined["domain"].eq(row.domain)
            & combined["available_at_ts"].lt(row.available_at_ts)
        ]
        if row.domain == "fundamentals":
            history = history.loc[history["ticker"].eq(row.ticker)]
            key = f"ticker:{row.ticker}:{row.feature_id}"
            if key not in lookup:
                key = f"sector:{row.sector}:{row.feature_id}"
            if key not in lookup:
                key = f"global:{row.feature_id}"
        else:
            key = f"macro:{row.feature_id}"
        if history.empty or key not in lookup:
            continue
        previous = history.iloc[-1]
        elapsed = max(1, (row.period_end - previous["period_end"]).days)
        param = lookup[key]
        prediction = float(previous["model_value"]) + param.drift * elapsed
        scale = max(param.innovation_scale * np.sqrt(elapsed), 1.0e-6)
        standardized_errors.append(
            {
                "error": (float(row.model_value) - prediction) / scale,
                "domain": str(row.domain),
                "constraint_type": str(row.constraint_type),
            }
        )
    error_frame = pd.DataFrame(standardized_errors, columns=["error", "domain", "constraint_type"])
    errors = error_frame["error"].to_numpy("float64")
    scores: list[float] = []
    diagnostics: list[dict[str, Any]] = []
    for multiplier in noise_grid:
        sigma = max(float(multiplier), 1.0e-12)
        terms = np.log(sigma) + 0.5 * (errors / sigma) ** 2
        score = float(np.mean(terms)) if len(errors) else 0.0
        scores.append(score)
        domain_contributions = {
            domain: float(terms[error_frame["domain"].eq(domain).to_numpy()].sum() / len(terms))
            if len(terms)
            else 0.0
            for domain in ("macro", "fundamentals")
        }
        constraint_contributions = {
            constraint_type: {
                "event_count": int(mask.sum()),
                "contribution": float(terms[mask].sum() / len(terms)) if len(terms) else 0.0,
            }
            for constraint_type in sorted(error_frame["constraint_type"].unique())
            if (mask := error_frame["constraint_type"].eq(constraint_type).to_numpy()).any()
        }
        diagnostics.append(
            {
                "multiplier": float(multiplier),
                "nll_total_normalized": score,
                "event_count": len(errors),
                "macro_contribution": domain_contributions["macro"],
                "fundamental_contribution": domain_contributions["fundamentals"],
                "constraint_type_contributions": constraint_contributions,
            }
        )
    best = min(range(len(noise_grid)), key=lambda index: (scores[index], noise_grid[index]))
    warning_items = [f"constant_feature:{item.key}" for item in parameters if item.constant_feature]
    if best == len(noise_grid) - 1:
        warning_items.append("selected_noise_multiplier_at_upper_grid_boundary")
    warnings = tuple(warning_items)
    return CalibrationResult(
        parameters=tuple(parameters),
        noise_grid=noise_grid,
        validation_scores=tuple(scores),
        selected_noise_multiplier=float(noise_grid[best]),
        criterion="normalized_gaussian_nll_on_next_official_event",
        train_event_count=len(train),
        validation_event_count=len(validation),
        deduplicated_event_count=len(events),
        warnings=warnings,
        validation_diagnostics=tuple(diagnostics),
        tie_break="lowest_multiplier",
    )
