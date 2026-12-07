"""Spacing-aware, leakage-guarded curvature calculations for corrected studies."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from rebound.corrected.lineage import assert_no_target_leakage


def validate_curvature_contract(
    features: Sequence[str], target: str, lineage: Mapping[str, Sequence[str]]
) -> None:
    """Require a target not constructed from the selected predictors."""
    assert_no_target_leakage(features, target, lineage)


def deterministic_regressor(seed: int, *, n_estimators: int, max_depth: int | None) -> RandomForestRegressor:
    """Build an explicitly parameterized, reproducible model; no hidden defaults."""
    return RandomForestRegressor(
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=seed,
    )


def surface_derivatives(surface: np.ndarray, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, ...]:
    """Return first and second derivatives using the actual normalized coordinates."""
    values = np.asarray(surface, dtype=float)
    x_values = np.asarray(x, dtype=float)
    y_values = np.asarray(y, dtype=float)
    if values.shape != (len(x_values), len(y_values)):
        raise ValueError("Surface shape must be (len(x), len(y))")
    if len(x_values) < 3 or len(y_values) < 3:
        raise ValueError("At least three coordinates per axis are required")
    if np.any(np.diff(x_values) <= 0) or np.any(np.diff(y_values) <= 0):
        raise ValueError("Coordinates must be strictly increasing")
    dx, dy = np.gradient(values, x_values, y_values, edge_order=2)
    dxx = np.gradient(dx, x_values, axis=0, edge_order=2)
    dyy = np.gradient(dy, y_values, axis=1, edge_order=2)
    dxy = np.gradient(dx, y_values, axis=1, edge_order=2)
    return dx, dy, dxx, dyy, dxy


def high_risk_curvature(
    surface: np.ndarray,
    risk_probability: np.ndarray,
    x: np.ndarray,
    y: np.ndarray,
    *,
    threshold: float = 0.90,
) -> dict[str, float | int]:
    """Apply the paper's P >= 0.90 mask to a spacing-aware derivative surface."""
    risk = np.asarray(risk_probability, dtype=float)
    if risk.shape != np.asarray(surface).shape:
        raise ValueError("Risk probability and response surface must share a shape")
    if not 0 <= threshold <= 1:
        raise ValueError("Risk threshold must be in [0, 1]")
    mask = risk >= threshold
    if not mask.any():
        raise ValueError("No grid cells satisfy the high-risk threshold")
    _, _, dxx, dyy, dxy = surface_derivatives(surface, x, y)
    return {
        "curvature_strength": float(np.max(np.abs(dxx[mask])) + np.max(np.abs(dyy[mask]))),
        "interaction_strength": float(np.max(np.abs(dxy[mask]))),
        "high_risk_cells": int(mask.sum()),
    }


def conditional_surface(
    model: RandomForestRegressor,
    feature_names: Sequence[str],
    x_feature: str,
    y_feature: str,
    x: np.ndarray,
    y: np.ndarray,
    reference_values: Mapping[str, float],
) -> np.ndarray:
    """Predict a 2-D surface only with an explicit declared reference profile."""
    required = set(feature_names) - {x_feature, y_feature}
    if x_feature not in feature_names or y_feature not in feature_names:
        raise ValueError("Surface axes must be model features")
    if set(reference_values) != required:
        raise ValueError("Reference values must specify exactly every non-axis feature")
    xx, yy = np.meshgrid(x, y, indexing="ij")
    rows = pd.DataFrame({name: np.full(xx.size, reference_values.get(name, 0.0)) for name in feature_names})
    rows[x_feature] = xx.ravel()
    rows[y_feature] = yy.ravel()
    return model.predict(rows).reshape(xx.shape)
