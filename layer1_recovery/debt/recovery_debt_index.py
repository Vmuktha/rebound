import numpy as np
import pandas as pd

# =========================================
# CONFIG (Scientific Regularization)
# =========================================
MIN_WIDTH = 0.05        # prevents division explosion
MAX_RDI = 100.0         # ecological cap

DIRECTION_LOWER = "lower_is_stress"
DIRECTION_HIGHER = "higher_is_stress"
DIRECTION_SYMMETRIC = "symmetric"
VALID_DIRECTIONS = {DIRECTION_LOWER, DIRECTION_HIGHER, DIRECTION_SYMMETRIC}


# =========================================
# STEP 1: INSTANTANEOUS DEBT
# =========================================
def compute_instantaneous_debt(row, baseline, direction=DIRECTION_SYMMETRIC):
    """Return the instantaneous recovery debt for one observation.

    ``direction`` is the per-indicator adverse direction:

    - ``lower_is_stress``: only values below the RRM lower bound count.
    - ``higher_is_stress``: only values above the RRM upper bound count.
    - ``symmetric``: both tails count (historical v1 behaviour).

    The envelope width floor and saturation cap are shared by all modes.
    Values inside the envelope and values on the favourable side always
    produce exactly zero debt.
    """
    if direction not in VALID_DIRECTIONS:
        raise ValueError(
            f"Unknown RDI direction {direction!r}; expected one of "
            f"{sorted(VALID_DIRECTIONS)}"
        )

    month = row["month"]
    value = row["value"]

    if month not in baseline:
        return 0.0

    low = baseline[month]["low"]
    high = baseline[month]["high"]

    if not (np.isfinite(low) and np.isfinite(high)):
        return float("nan")
    if not np.isfinite(value):
        return float("nan")

    if low <= value <= high:
        return 0.0

    width = max(high - low, MIN_WIDTH)

    if direction == DIRECTION_LOWER:
        debt = max(0.0, (low - value) / width)
    elif direction == DIRECTION_HIGHER:
        debt = max(0.0, (value - high) / width)
    else:  # symmetric legacy mode
        if value < low:
            debt = (low - value) / width
        else:
            debt = (value - high) / width

    return min(debt, MAX_RDI)


# =========================================
# STEP 2: ACCUMULATE DEBT
# =========================================
def compute_recovery_debt(df, baseline, direction=DIRECTION_SYMMETRIC):

    df = df.copy()
    df = df.sort_values("date").reset_index(drop=True)

    df["month"] = df["date"].dt.month
    df["instantaneous_debt"] = 0.0
    df["recovery_debt_index"] = 0.0

    cumulative_debt = 0.0
    previous_event: int | None = None

    for i in range(len(df)):

        row = df.loc[i]

        # STRICT CONDITION: reset cumulative debt at each new event
        current_event = row.get("recovery_event_id", 0)
        if previous_event is not None and current_event != previous_event:
            cumulative_debt = 0.0
        previous_event = current_event

        # STRICT CONDITION
        if row.get("recovery_window", 0) == 1:

            debt = compute_instantaneous_debt(row, baseline, direction=direction)
            if np.isnan(debt):
                # A missing observation is unknown, not zero debt. Keep the
                # row missing and let later known months continue from the
                # last known cumulative value.
                df.loc[i, "instantaneous_debt"] = np.nan
                df.loc[i, "recovery_debt_index"] = np.nan
                continue

            cumulative_debt += debt
            cumulative_debt = min(cumulative_debt, MAX_RDI)

            df.loc[i, "instantaneous_debt"] = debt
            df.loc[i, "recovery_debt_index"] = cumulative_debt

        else:
            # reset outside recovery window
            cumulative_debt = 0.0

    return df
