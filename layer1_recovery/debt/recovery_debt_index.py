import numpy as np
import pandas as pd

# ===============================
# STEP 1: INSTANTANEOUS DEBT
# ===============================

def compute_instantaneous_debt(row, baseline):
    """
    Computes recovery deviation at a single timestep.
    """

    month = row["month"]
    value = row["value"]

    if month not in baseline:
        return 0.0

    low = baseline[month]["low"]
    high = baseline[month]["high"]

    if low <= value <= high:
        return 0.0

    width = high - low
    if width == 0:
        return 0.0

    if value < low:
        return (low - value) / width
    else:
        return (value - high) / width


# ===============================
# STEP 2: ACCUMULATE DEBT
# ===============================

def compute_recovery_debt(df, baseline):
    """
    Adds:
    - instantaneous_debt
    - recovery_debt_index (RDI)
    """

    df = df.copy()
    df["month"] = df["date"].dt.month
    df["instantaneous_debt"] = 0.0
    df["recovery_debt_index"] = 0.0

    in_recovery = False
    cumulative_debt = 0.0

    for idx, row in df.iterrows():

        if row.get("stress_end", 0) == 1:
            in_recovery = True
            cumulative_debt = 0.0

        if row.get("stress_start", 0) == 1:
            in_recovery = False
            cumulative_debt = 0.0

        if in_recovery:
            debt = compute_instantaneous_debt(row, baseline)
            cumulative_debt += debt
            df.at[idx, "instantaneous_debt"] = debt
            df.at[idx, "recovery_debt_index"] = cumulative_debt

    return df
