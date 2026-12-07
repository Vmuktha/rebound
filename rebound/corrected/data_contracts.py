"""Six-basin data checks that precede any corrected analysis."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

import pandas as pd


SIX_BASINS = ("narmada", "mahanadi", "sabarmati", "godavari", "krishna", "kaveri")


def reconcile_basins(frame: pd.DataFrame, expected: Iterable[str] = SIX_BASINS) -> dict[str, list[str]]:
    """Report missing and unexpected basins without modifying the supplied data."""
    if "basin" not in frame.columns:
        raise ValueError("Data require a 'basin' column")
    expected_set = set(expected)
    observed = set(frame["basin"].dropna().astype(str).str.lower())
    return {
        "missing": sorted(expected_set - observed),
        "unexpected": sorted(observed - expected_set),
        "present": sorted(expected_set & observed),
    }


def require_unique_grid_records(frame: pd.DataFrame, keys: Sequence[str] = ("basin", "grid_id")) -> None:
    """Reject duplicate basin-grid records in an analysis-ready aggregate table."""
    missing = [key for key in keys if key not in frame.columns]
    if missing:
        raise ValueError(f"Missing grid keys: {', '.join(missing)}")
    if frame.duplicated(list(keys)).any():
        raise ValueError("Duplicate basin-grid records are not valid aggregate inputs")
