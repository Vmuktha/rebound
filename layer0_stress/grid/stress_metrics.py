"""Pure Layer-0 stress calculations extracted from the historical runner.

These helpers preserve the runner's existing formulas. They do not define a
new scientific method and deliberately retain its strict ``CSI > threshold``
classification boundary.
"""

from __future__ import annotations

import pandas as pd


STRESS_Z_THRESHOLD = 1.0
_DIRECTION_MULTIPLIERS = {
    "rainfall": -1,
    "ndvi": -1,
    "soil_moisture": -1,
    "lst": 1,
}


def compute_zscore(frame: pd.DataFrame) -> pd.DataFrame:
    """Return the historical monthly, per-grid seasonal z-score calculation."""
    result = frame.copy()
    result["month"] = result["date"].dt.month
    climatology = (
        result.groupby(["lat", "lon", "month"])["value"]
        .agg(["mean", "std"])
        .reset_index()
    )
    result = result.merge(climatology, on=["lat", "lon", "month"], how="left")
    result["z"] = (result["value"] - result["mean"]) / (result["std"] + 1e-6)
    return result


def align_indicator_zscore(zscore: pd.Series, indicator: str) -> pd.Series:
    """Orient a z-score so larger values indicate greater stress."""
    try:
        multiplier = _DIRECTION_MULTIPLIERS[indicator]
    except KeyError as exc:
        raise ValueError(f"Unknown indicator: {indicator}") from exc
    return multiplier * zscore


def classify_stress(csi: pd.Series, threshold: float = STRESS_Z_THRESHOLD) -> pd.Series:
    """Apply the historical strict composite-stress threshold."""
    return (csi > threshold).astype(int)
