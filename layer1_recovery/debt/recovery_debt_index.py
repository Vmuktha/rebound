import numpy as np
import pandas as pd

# =========================================
# CONFIG (Scientific Regularization)
# =========================================
MIN_WIDTH = 0.05        # prevents division explosion
MAX_RDI = 100.0         # ecological cap


# =========================================
# STEP 1: INSTANTANEOUS DEBT
# =========================================
def compute_instantaneous_debt(row, baseline):

    month = row["month"]
    value = row["value"]

    if month not in baseline:
        return 0.0

    low = baseline[month]["low"]
    high = baseline[month]["high"]

    if low <= value <= high:
        return 0.0

    width = max(high - low, MIN_WIDTH)

    if value < low:
        debt = (low - value) / width
    else:
        debt = (value - high) / width

    return min(debt, MAX_RDI)


# =========================================
# STEP 2: ACCUMULATE DEBT
# =========================================
def compute_recovery_debt(df, baseline):

    df = df.copy()
    df = df.sort_values("date").reset_index(drop=True)

    df["month"] = df["date"].dt.month
    df["instantaneous_debt"] = 0.0
    df["recovery_debt_index"] = 0.0

    cumulative_debt = 0.0

    for i in range(len(df)):

        row = df.loc[i]

        # 🔥 STRICT CONDITION
        if row.get("recovery_window", 0) == 1:

            debt = compute_instantaneous_debt(row, baseline)
            cumulative_debt += debt
            cumulative_debt = min(cumulative_debt, MAX_RDI)

            df.loc[i, "instantaneous_debt"] = debt
            df.loc[i, "recovery_debt_index"] = cumulative_debt

        else:
            # reset outside recovery window
            cumulative_debt = 0.0

    return df