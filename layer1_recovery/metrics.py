"""Formula-preserving recovery metrics that can be tested without data files."""

from __future__ import annotations

import pandas as pd


RDI_COLUMNS = ("rdi_ndvi", "rdi_lst", "rdi_sm")


def aggregate_srri(frame: pd.DataFrame) -> pd.Series:
    """Compute the historical unweighted three-indicator SRRI arithmetic mean.

    Explicit addition, rather than a row-wise mean, deliberately preserves the
    existing behaviour: a missing component produces a missing SRRI.
    """
    missing = [column for column in RDI_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"SRRI requires columns: {', '.join(missing)}")
    return (frame["rdi_ndvi"] + frame["rdi_lst"] + frame["rdi_sm"]) / 3.0
