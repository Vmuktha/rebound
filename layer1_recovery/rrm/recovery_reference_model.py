import pandas as pd
import numpy as np

# ===============================
# CONFIG
# ===============================

GAMMA = 0.75          # Envelope width scaling
TAU_R = 6             # Max allowed recovery duration (months)
K_STABLE = 2          # Consecutive stable months required


# ===============================
# STEP 1: SEASONAL BASELINE
# ===============================

def compute_recovery_baseline(df):

    df = df.copy()
    df["month"] = df["date"].dt.month

    baseline = {}

    for m in range(1, 13):

        vals = df[
            (df["month"] == m) &
            (df["stress_state"] == 0) &
            (df["recovery_window"] == 0)
        ]["value"].dropna()

        if len(vals) < 8:   # require sufficient stability samples
            continue

        median = np.median(vals)
        iqr = np.percentile(vals, 75) - np.percentile(vals, 25)

        if iqr == 0:
            iqr = np.std(vals)
            if iqr == 0:
                iqr = 1e-6

        baseline[m] = {
            "median": median,
            "iqr": iqr,
            "low": median - GAMMA * iqr,
            "high": median + GAMMA * iqr,
            "n": len(vals)
        }

    return baseline


# ===============================
# STEP 2: RECOVERY TRAJECTORY
# ===============================

def evaluate_recovery(df, baseline):

    df = df.copy().sort_values("date").reset_index(drop=True)

    df["month"] = df["date"].dt.month
    df["in_recovery_envelope"] = 0
    df["months_since_stress_end"] = np.nan
    df["recovery_phase"] = 0

    last_stress_end = None

    for i in range(len(df)):

        row = df.loc[i]

        # Detect stress end
        if row.get("stress_end", 0) == 1:
            last_stress_end = row["date"]

        # Compute months since stress end
        if last_stress_end is not None:
            delta = (row["date"].to_period("M") -
                     last_stress_end.to_period("M")).n
            df.loc[i, "months_since_stress_end"] = delta

            if delta >= 0:
                df.loc[i, "recovery_phase"] = 1

        # Envelope check
        m = row["month"]
        if m in baseline:
            bounds = baseline[m]
            if bounds["low"] <= row["value"] <= bounds["high"]:
                df.loc[i, "in_recovery_envelope"] = 1

    return df


# ===============================
# STEP 3: DECLARE RECOVERY
# ===============================

def detect_recovery(df):

    df = df.copy().reset_index(drop=True)
    df["recovery_achieved"] = 0

    stable_run = (
        df["in_recovery_envelope"]
        .rolling(window=K_STABLE, min_periods=K_STABLE)
        .sum()
    )

    for i in range(len(df)):

        if (
            df.loc[i, "recovery_phase"] == 1 and
            pd.notna(df.loc[i, "months_since_stress_end"]) and
            df.loc[i, "months_since_stress_end"] <= TAU_R and
            stable_run.iloc[i] >= K_STABLE
        ):
            df.loc[i, "recovery_achieved"] = 1

    return df


# ===============================
# FULL PIPELINE
# ===============================

def run_rrm(df):

    baseline = compute_recovery_baseline(df)

    if len(baseline) == 0:
        return None

    df = evaluate_recovery(df, baseline)
    df = detect_recovery(df)

    return df, baseline