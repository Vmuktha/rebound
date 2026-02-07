import pandas as pd
import numpy as np

# ===============================
# CONFIG (DOMAIN-INFORMED)
# ===============================

GAMMA = 0.75     # envelope width
TAU_R = 6        # max recovery latency (months)
K_STABLE = 2     # stability requirement


# ===============================
# STEP 1: COMPUTE BASELINE
# ===============================

def compute_recovery_baseline(df):
    """
    df must contain:
    - date
    - value (response indicator)
    - stress_state
    """

    df = df.copy()
    df["month"] = df["date"].dt.month

    baseline = {}

    for m in range(1, 13):
        vals = df[
            (df["month"] == m) &
            (df["stress_state"] == 0)
        ]["value"].dropna()

        if len(vals) < 10:
            continue

        median = np.median(vals)
        iqr = np.percentile(vals, 75) - np.percentile(vals, 25)

        baseline[m] = {
            "median": median,
            "iqr": iqr,
            "low": median - GAMMA * iqr,
            "high": median + GAMMA * iqr
        }

    return baseline


# ===============================
# STEP 2: TRACK RECOVERY TRAJECTORY
# ===============================

def evaluate_recovery(df, baseline):
    """
    Adds:
    - in_recovery_envelope
    - months_since_stress_end
    """

    df = df.copy()
    df["month"] = df["date"].dt.month
    df["in_recovery_envelope"] = 0
    df["months_since_stress_end"] = np.nan

    last_stress_end = None

    for idx, row in df.iterrows():

        if row.get("stress_end", 0) == 1:
            last_stress_end = row["date"]

        if last_stress_end is not None:
            delta = (row["date"].to_period("M") -
                     last_stress_end.to_period("M")).n
            df.at[idx, "months_since_stress_end"] = delta

        m = row["month"]
        if m not in baseline:
            continue

        bounds = baseline[m]
        if bounds["low"] <= row["value"] <= bounds["high"]:
            df.at[idx, "in_recovery_envelope"] = 1

    return df


# ===============================
# STEP 3: DECLARE RECOVERY ACHIEVED
# ===============================

def detect_recovery(df):
    """
    Adds:
    - recovery_achieved (0/1)
    """

    df = df.copy()
    df["recovery_achieved"] = 0

    stable_run = (
        df["in_recovery_envelope"]
        .rolling(window=K_STABLE, min_periods=K_STABLE)
        .sum()
    )

    for idx, row in df.iterrows():
        if (
            stable_run.iloc[idx] >= K_STABLE and
            row["months_since_stress_end"] is not None and
            row["months_since_stress_end"] <= TAU_R
        ):
            df.at[idx, "recovery_achieved"] = 1

    return df


# ===============================
# FULL RRM PIPELINE
# ===============================

def run_rrm(df):
    """
    Input:
    - date
    - value (response indicator)
    - stress_state
    - stress_end

    Output:
    - recovery_achieved
    """

    baseline = compute_recovery_baseline(df)
    df = evaluate_recovery(df, baseline)
    df = detect_recovery(df)

    return df, baseline
