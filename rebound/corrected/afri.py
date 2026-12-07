"""AFRI calculation contracts for descriptive, not independently validated, use."""

from __future__ import annotations

import pandas as pd

from rebound.corrected.lineage import assert_independent_evaluation
from layer1_recovery.metrics import aggregate_srri


def cluster_elasticity(frame: pd.DataFrame, *, cluster_column: str, event_column: str) -> pd.Series:
    """Calculate lambda_r from an explicit cluster-based event history.

    A missing cluster field is an error; the historical failure-frequency
    fallback is deliberately not used in corrected analyses.
    """
    for column in (cluster_column, event_column):
        if column not in frame.columns:
            raise ValueError(f"AFRI requires '{column}'")
    if frame[cluster_column].isna().any():
        raise ValueError("AFRI cluster labels may not be missing")
    probabilities = frame.groupby(cluster_column, dropna=False)[event_column].mean()
    return frame[cluster_column].map(probabilities)


def calculate_afri(frame: pd.DataFrame, curvature: float, lambda_r: pd.Series) -> pd.Series:
    """Return lambda_r * kappa_b * mean(RDI_NDVI, RDI_LST, RDI_SM)."""
    if len(lambda_r) != len(frame):
        raise ValueError("lambda_r must align one-to-one with the feature frame")
    return lambda_r.astype(float) * float(curvature) * aggregate_srri(frame)


def require_independent_afri_evaluation(
    afri_lineage: tuple[str, ...], label_lineage: tuple[str, ...]
) -> None:
    """Reject AUC claims when AFRI and label share construction components."""
    assert_independent_evaluation(afri_lineage, label_lineage)
