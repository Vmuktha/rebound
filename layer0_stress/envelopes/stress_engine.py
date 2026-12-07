import pandas as pd
import numpy as np

# ===============================
# CONFIG (LOCKED DEFAULTS)
# ===============================

ALPHA = 0.5   # normal envelope width
BETA = 1.5    # severe stress threshold
TAU_S = 2     # persistence window (months)

# stress polarity:
# -1 means "lower than normal = stress"
STRESS_POLARITY = -1


# ===============================
# STEP 1: COMPUTE MONTHLY ENVELOPES
# ===============================

def compute_monthly_envelopes(df):
    """
    df must have columns: ['date', 'value']
    date must be datetime
    """

    df = df.copy()
    df["month"] = df["date"].dt.month

    envelopes = {}

    for m in range(1, 13):
        vals = df[df["month"] == m]["value"].dropna()

        if len(vals) < 10:
            raise ValueError(f"Not enough data for month {m}")

        median = np.median(vals)
        q25 = np.percentile(vals, 25)
        q75 = np.percentile(vals, 75)
        iqr = q75 - q25

        envelopes[m] = {
            "median": median,
            "iqr": iqr,
            "normal_low": median - ALPHA * iqr,
            "stress_low": median - BETA * iqr
        }

    return envelopes


# ===============================
# STEP 2: CLASSIFY STRESS STATE
# ===============================

def classify_stress(df, envelopes):
    """
    Adds columns:
    - stress_flag
    - severe_flag
    """

    df = df.copy()
    df["month"] = df["date"].dt.month
    df["stress_flag"] = 0
    df["severe_flag"] = 0

    for idx, row in df.iterrows():
        m = row["month"]
        val = row["value"]

        env = envelopes[m]

        z = STRESS_POLARITY * (val - env["median"])

        if z < STRESS_POLARITY * (env["stress_low"] - env["median"]):
            df.at[idx, "severe_flag"] = 1
            df.at[idx, "stress_flag"] = 1
        elif z < STRESS_POLARITY * (env["normal_low"] - env["median"]):
            df.at[idx, "stress_flag"] = 1

    return df


# ===============================
# STEP 3: APPLY PERSISTENCE
# ===============================

def detect_stress_events(df):
    """
    Outputs:
    - stress_state (0/1)
    """

    df = df.copy()
    df["stress_state"] = 0

    rolling_sum = (
        df["stress_flag"]
        .rolling(window=TAU_S, min_periods=TAU_S)
        .sum()
    )

    df.loc[rolling_sum >= TAU_S, "stress_state"] = 1

    return df


# ===============================
# FULL PIPELINE
# ===============================

def run_layer0(df):
    """
    df: DataFrame with ['date', 'value']
    """

    envelopes = compute_monthly_envelopes(df)
    df = classify_stress(df, envelopes)
    df = detect_stress_events(df)

    return df, envelopes
