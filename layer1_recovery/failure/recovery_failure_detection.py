import pandas as pd
import numpy as np

# ===============================
# CONFIG
# ===============================

MIN_POST_RECOVERY_MONTHS = 3
TREND_WINDOW = 4  # months


# ===============================
# FAILURE TYPE 1: DELAYED RECOVERY
# ===============================

def detect_delayed_recovery(df):
    """
    Adds:
    - delayed_recovery_failure
    """

    df = df.copy()
    df["delayed_recovery_failure"] = 0

    for idx, row in df.iterrows():
        if (
            row.get("recovery_window", 0) == 1 and
            row.get("recovery_achieved", 0) == 0 and
            row.get("months_since_stress_end", 0) is not None and
            row["months_since_stress_end"] > 0
        ):
            if row["months_since_stress_end"] > df["months_since_stress_end"].max():
                df.at[idx, "delayed_recovery_failure"] = 1

    return df


# ===============================
# FAILURE TYPE 2: FALSE RECOVERY
# ===============================

def detect_false_recovery(df):
    """
    Adds:
    - false_recovery
    """

    df = df.copy()
    df["false_recovery"] = 0

    recovered = df["recovery_achieved"] == 1

    for idx in range(len(df)):
        if recovered.iloc[idx]:
            # look ahead
            for j in range(1, MIN_POST_RECOVERY_MONTHS + 1):
                if idx + j >= len(df):
                    break
                if df.iloc[idx + j]["in_recovery_envelope"] == 0:
                    df.at[idx + j, "false_recovery"] = 1
                    break

    return df


# ===============================
# FAILURE TYPE 3: PERSISTENT DEGRADATION
# ===============================

def detect_persistent_degradation(df):
    """
    Adds:
    - persistent_degradation
    """

    df = df.copy()
    df["persistent_degradation"] = 0

    for idx in range(len(df) - TREND_WINDOW):
        window = df.iloc[idx: idx + TREND_WINDOW]

        if window["recovery_window"].sum() == TREND_WINDOW:
            y = window["value"].values
            x = np.arange(len(y))

            slope = np.polyfit(x, y, 1)[0]

            if slope < 0:
                df.at[idx + TREND_WINDOW - 1, "persistent_degradation"] = 1

    return df


# ===============================
# FULL FAILURE PIPELINE
# ===============================

def run_recovery_failure_detection(df):
    """
    Input df must contain:
    - date
    - value
    - recovery_window
    - recovery_achieved
    - months_since_stress_end
    - in_recovery_envelope
    """

    df = detect_delayed_recovery(df)
    df = detect_false_recovery(df)
    df = detect_persistent_degradation(df)

    df["recovery_failure"] = (
        df["delayed_recovery_failure"] |
        df["false_recovery"] |
        df["persistent_degradation"]
    ).astype(int)

    return df
