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

def detect_delayed_recovery(df, tau_r=TAU_R, min_post_recovery_months=MIN_POST_RECOVERY_MONTHS, indicator=None, event_column=None, observation_column=None):

    df = df.copy()
    df["delayed_recovery_failure"] = 0

    for idx, row in df.iterrows():

        if (
            row.get("recovery_phase", 0) == 1 and
            row.get("recovery_achieved", 0) == 0 and
            pd.notna(row.get("months_since_stress_end")) and
            row["months_since_stress_end"] > tau_r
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

def detect_persistent_degradation(
    df,
    trend_window=TREND_WINDOW,
    slope_threshold=SLOPE_THRESHOLD,
    direction="symmetric",
):
    """Flag a sustained adverse trend over ``trend_window`` months.

    Direction convention:

    - ``lower_is_stress`` (NDVI, soil moisture): adverse trend is negative.
    - ``higher_is_stress`` (LST): adverse trend is positive.
    - ``symmetric``: historical legacy behaviour, negative trend for every
      indicator (used by v1 compatibility runs only).
    """
    if direction not in {"lower_is_stress", "higher_is_stress", "symmetric"}:
        raise ValueError(
            f"Unknown persistent-degradation direction {direction!r}"
        )

    df = df.copy()
    df["persistent_degradation"] = 0

    threshold = float(slope_threshold)
    if direction == "lower_is_stress":
        adverse = lambda slope: slope < threshold
    elif direction == "higher_is_stress":
        adverse = lambda slope: slope > abs(threshold)
    else:  # symmetric legacy behaviour
        adverse = lambda slope: slope < threshold

    for idx in range(len(df) - trend_window):

        window = df.iloc[idx: idx + trend_window]

        if window["recovery_phase"].sum() == trend_window:

            y = window["value"].values
            x = np.arange(len(y))

            slope = np.polyfit(x, y, 1)[0]

            if adverse(slope):
                df.at[idx + trend_window - 1, "persistent_degradation"] = 1

    return df


# ===============================
# FULL FAILURE PIPELINE
# ===============================

def run_recovery_failure_detection(df, tau_r=TAU_R, min_post_recovery_months=MIN_POST_RECOVERY_MONTHS, trend_window=TREND_WINDOW, slope_threshold=SLOPE_THRESHOLD, indicator=None, event_column=None, observation_column=None, direction="symmetric"):

    df = detect_delayed_recovery(df, tau_r=tau_r, min_post_recovery_months=min_post_recovery_months, indicator=indicator, event_column=event_column, observation_column=observation_column)
    df = detect_false_recovery(df)
    df = detect_persistent_degradation(
        df,
        trend_window=trend_window,
        slope_threshold=slope_threshold,
        direction=direction,
    )

    df["recovery_failure"] = (
        df["delayed_recovery_failure"] |
        df["false_recovery"] |
        df["persistent_degradation"]
    ).astype(int)

    return df