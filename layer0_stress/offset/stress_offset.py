import pandas as pd

# ===============================
# CONFIG
# ===============================

TAU_E = 2  # persistence for stress offset


# ===============================
# STEP 1: DETECT STRESS EVENTS
# ===============================

def detect_stress_events(df):
    """
    df must contain:
    - date
    - stress_state (0/1)

    Adds:
    - stress_start
    - stress_end
    """

    df = df.copy()
    df["stress_start"] = 0
    df["stress_end"] = 0

    prev = df["stress_state"].shift(1).fillna(0)

    df.loc[(df["stress_state"] == 1) & (prev == 0), "stress_start"] = 1

    return df


# ===============================
# STEP 2: DETECT STRESS OFFSET
# ===============================

def detect_stress_offset(df):
    """
    Marks stress_end only after TAU_E
    consecutive non-stress months.
    """

    df = df.copy()

    non_stress_run = (
        (df["stress_state"] == 0)
        .astype(int)
        .rolling(window=TAU_E, min_periods=TAU_E)
        .sum()
    )

    df.loc[non_stress_run == TAU_E, "stress_end"] = 1

    return df


# ===============================
# STEP 3: DEFINE RECOVERY WINDOW
# ===============================

def define_recovery_window(df):
    """
    Adds:
    - recovery_window (0/1)
    """

    df = df.copy()
    df["recovery_window"] = 0

    in_recovery = False

    for idx, row in df.iterrows():
        if row["stress_end"] == 1:
            in_recovery = True

        if row["stress_start"] == 1:
            in_recovery = False

        df.at[idx, "recovery_window"] = int(in_recovery)

    return df


# ===============================
# FULL PIPELINE
# ===============================

def run_stress_offset_pipeline(df):
    """
    Input:
    - date
    - stress_state

    Output:
    - stress_start
    - stress_end
    - recovery_window
    """

    df = detect_stress_events(df)
    df = detect_stress_offset(df)
    df = define_recovery_window(df)

    return df
