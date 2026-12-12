"""Formula-preserving recovery metrics that can be tested without data files."""

from __future__ import annotations

import numpy as np
import pandas as pd


RDI_COLUMNS = ("rdi_ndvi", "rdi_lst", "rdi_sm")


def aggregate_srri(
    frame: pd.DataFrame,
    missing_policy: str = "propagate",
    min_components: int = 3,
) -> pd.Series:
    """Compute the historical unweighted three-indicator SRRI arithmetic mean.

    Explicit addition, rather than a row-wise mean, deliberately preserves the
    existing behaviour: a missing component produces a missing SRRI.

    Parameters
    ----------
    frame : pd.DataFrame
        DataFrame with RDI columns (rdi_ndvi, rdi_lst, rdi_sm).
    missing_policy : {"propagate", "available"}, default "propagate"
        - "propagate": if any required component is missing or NaN, SRRI is NaN.
        - "available": aggregate available components only, subject to min_components.
    min_components : int, default 3
        Minimum number of valid components required when missing_policy="available".
        Must be between 1 and len(RDI_COLUMNS). Default 3.

    Returns
    -------
    pd.Series
        SRRI values with the same index as the input DataFrame.

    Raises
    ------
    ValueError
        If a required RDI column is missing from the DataFrame.
        If missing_policy is not "propagate" or "available".
        If min_components is not in [1, len(RDI_COLUMNS)].
    """
    # Validate required columns exist
    missing = [column for column in RDI_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"SRRI requires columns: {', '.join(missing)}")

    # Validate min_components
    if not (1 <= min_components <= len(RDI_COLUMNS)):
        raise ValueError(
            f"min_components must be between 1 and {len(RDI_COLUMNS)}, "
            f"got {min_components}"
        )

    # Get the sub-DataFrame of RDI columns (use list() because pd.DataFrame[tuple]
    # raises KeyError; convert to list for reliable column selection.
    rdi_frame = frame[list(RDI_COLUMNS)]

    if missing_policy == "propagate":
        # If any component is NaN/missing, SRRI is NaN.
        # Explicit addition preserves NaN propagation (nan + x = nan).
        return (rdi_frame["rdi_ndvi"] + rdi_frame["rdi_lst"] + rdi_frame["rdi_sm"]) / 3.0

    elif missing_policy == "available":
        # Count valid (non-NaN) components per row
        valid_counts = rdi_frame.notna().sum(axis=1)

        # If fewer than min_components are valid, SRRI is NaN
        NaN_mask = valid_counts < min_components

        # Compute sum of valid components only per row.
        # For each row, add only the components that are not NaN.
        # We do this by masking out NaN values before summing.
        sums = np.zeros(len(frame), dtype=float)
        for col in RDI_COLUMNS:
            col_values = rdi_frame[col].values.astype(float)
            # Only add the value if it's not NaN; np.where handles the masking
            sums += np.where(np.isnan(col_values), 0.0, col_values)

        # Divide by valid count; np.where to set NaN where count < min_components
        with np.errstate(invalid="ignore"):
            result = np.where(
                NaN_mask,
                np.nan,
                sums / valid_counts.clip(lower=1),
            )
        return pd.Series(result, index=frame.index, dtype=float)

    else:
        raise ValueError(
            f"Invalid missing_policy: {missing_policy!r}. "
            f"Must be 'propagate' or 'available'."
        )
