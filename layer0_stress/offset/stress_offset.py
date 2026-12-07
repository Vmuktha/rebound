import pandas as pd
import numpy as np

# ===============================
# CONFIG
# ===============================

TAU_E = 5      # Stress persistence for offset
TAU_R = 6      # Maximum allowed recovery duration (months)


# ===============================
# STEP 1: DETECT STRESS EVENTS
# ===============================

def detect_stress_events(df):

    df = df.copy()
    df = df.sort_values("date").reset_index(drop=True)

    df["stress_start"] = 0
    df["stress_end"] = 0

    prev = df["stress_state"].shift(1).fillna(0)

    df.loc[(df["stress_state"] == 1) & (prev == 0), "stress_start"] = 1

    return df


# ===============================
# STEP 2: DETECT STRESS OFFSET
# ===============================

def detect_stress_offset(df):

    df = df.copy()
    df = df.sort_values("date").reset_index(drop=True)

    df["stress_end"] = 0

    zero_count = 0
    in_stress = False

    for i in range(len(df)):

        if df.loc[i, "stress_state"] == 1:
            in_stress = True
            zero_count = 0

        else:
            if in_stress:
                zero_count += 1

                if zero_count == TAU_E:
                    df.loc[i, "stress_end"] = 1
                    in_stress = False
                    zero_count = 0

    return df


# ===============================
# STEP 3: ELITE RECOVERY WINDOW
# ===============================

def define_recovery_window(df):

    df = df.copy()
    df = df.sort_values("date").reset_index(drop=True)

    df["recovery_window"] = 0
    df["months_since_stress_end"] = np.nan

    last_stress_end = None

    for i in range(len(df)):

        row = df.loc[i]

        if row["stress_end"] == 1:
            last_stress_end = row["date"]

        if last_stress_end is not None:

            delta = (row["date"].to_period("M") -
                     last_stress_end.to_period("M")).n

            df.loc[i, "months_since_stress_end"] = delta

            # Elite bounded recovery logic
            if (
                0 < delta <= TAU_R and
                row["stress_state"] == 0
            ):
                df.loc[i, "recovery_window"] = 1

    return df


# ===============================
# FULL PIPELINE
# ===============================

def run_stress_offset_pipeline(df):

    df = detect_stress_events(df)
    df = detect_stress_offset(df)
    df = define_recovery_window(df)

    return df


def run_grid_stress_offset(df):

    results = []

    for (lat, lon), gdf in df.groupby(["lat", "lon"]):
        gdf = gdf.sort_values("date").copy()
        gdf = run_stress_offset_pipeline(gdf)
        results.append(gdf)

    return pd.concat(results)