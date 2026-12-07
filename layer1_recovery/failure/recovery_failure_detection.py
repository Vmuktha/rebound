import pandas as pd
import numpy as np

# ===============================
# CONFIG
# ===============================

TAU_R = 6
MIN_POST_RECOVERY_MONTHS = 3
TREND_WINDOW = 4
SLOPE_THRESHOLD = -0.01   # Avoid noise-triggered degradation


# ===============================
# FAILURE TYPE 1: DELAYED RECOVERY
# ===============================

def detect_delayed_recovery(df):

    df = df.copy()
    df["delayed_recovery_failure"] = 0

    for idx, row in df.iterrows():

        if (
            row.get("recovery_phase", 0) == 1 and
            row.get("recovery_achieved", 0) == 0 and
            pd.notna(row.get("months_since_stress_end")) and
            row["months_since_stress_end"] > TAU_R
        ):
            df.at[idx, "delayed_recovery_failure"] = 1

    return df


# ===============================
# FAILURE TYPE 2: FALSE RECOVERY
# ===============================

def detect_false_recovery(df):

    df = df.copy()
    df["false_recovery"] = 0

    for idx in range(len(df)):

        if df.loc[idx, "recovery_achieved"] == 1:

            for j in range(1, MIN_POST_RECOVERY_MONTHS + 1):

                if idx + j >= len(df):
                    break

                if df.loc[idx + j, "in_recovery_envelope"] == 0:
                    df.loc[idx + j, "false_recovery"] = 1
                    break

    return df


# ===============================
# FAILURE TYPE 3: PERSISTENT DEGRADATION
# ===============================

def detect_persistent_degradation(df):

    df = df.copy()
    df["persistent_degradation"] = 0

    for idx in range(len(df) - TREND_WINDOW):

        window = df.iloc[idx: idx + TREND_WINDOW]

        if window["recovery_phase"].sum() == TREND_WINDOW:

            y = window["value"].values
            x = np.arange(len(y))

            slope = np.polyfit(x, y, 1)[0]

            if slope < SLOPE_THRESHOLD:
                df.at[idx + TREND_WINDOW - 1, "persistent_degradation"] = 1

    return df


# ===============================
# FULL FAILURE PIPELINE
# ===============================

def run_recovery_failure_detection(df):

    df = detect_delayed_recovery(df)
    df = detect_false_recovery(df)
    df = detect_persistent_degradation(df)

    df["recovery_failure"] = (
        df["delayed_recovery_failure"] |
        df["false_recovery"] |
        df["persistent_degradation"]
    ).astype(int)

    return df