"""Illustrative counterfactual scenarios, explicitly not causal estimates."""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd


SCENARIO_INTERPRETATION = "illustrative scenario; not a causal intervention estimate"


def apply_bounded_shift(
    frame: pd.DataFrame, *, columns: Sequence[str], shift: float, lower: float = 0.0, upper: float = 1.0
) -> pd.DataFrame:
    """Return a shifted copy; caller must declare which variables are alterable."""
    if shift < 0:
        raise ValueError("Scenario shift must be non-negative")
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise ValueError(f"Scenario columns missing: {', '.join(missing)}")
    result = frame.copy()
    result[list(columns)] = np.clip(result[list(columns)].to_numpy(dtype=float) - shift, lower, upper)
    return result


def illustrative_escape_rate(
    baseline_scores: Sequence[float], post_scenario_scores: Sequence[float], *, threshold: float
) -> dict[str, float | int | str]:
    """Summarize score-threshold crossings under a declared illustrative scenario."""
    before = np.asarray(baseline_scores, dtype=float)
    after = np.asarray(post_scenario_scores, dtype=float)
    if before.shape != after.shape:
        raise ValueError("Baseline and scenario scores must align")
    high = before >= threshold
    if not high.any():
        raise ValueError("No baseline scores meet the high-risk threshold")
    escaped = high & (after < threshold)
    return {
        "threshold": float(threshold),
        "high_risk_count": int(high.sum()),
        "escape_rate": float(escaped.sum() / high.sum()),
        "interpretation": SCENARIO_INTERPRETATION,
    }
