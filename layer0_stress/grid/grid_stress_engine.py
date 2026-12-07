import pandas as pd
import numpy as np


# ===============================
# CONFIG
# ===============================

RAIN_Z_THRESHOLD = -1.0
NDVI_Z_THRESHOLD = -1.0
LST_Z_THRESHOLD = 1.0


def compute_monthly_zscore(df, value_col):
    df = df.copy()
    df["month"] = df["date"].dt.month

    df["mean"] = df.groupby("month")[value_col].transform("mean")
    df["std"] = df.groupby("month")[value_col].transform("std")

    df["z"] = (df[value_col] - df["mean"]) / df["std"]
    return df


def run_grid_stress(rain_df, ndvi_df, lst_df):

    # create grid_id
    for d in [rain_df, ndvi_df, lst_df]:
        d["grid_id"] = d["lat"].astype(str) + "_" + d["lon"].astype(str)

    rain_df = compute_monthly_zscore(rain_df, "rainfall")
    ndvi_df = compute_monthly_zscore(ndvi_df, "ndvi")
    lst_df = compute_monthly_zscore(lst_df, "lst")

    # merge
    df = rain_df.merge(
        ndvi_df[["date", "grid_id", "z"]],
        on=["date", "grid_id"],
        suffixes=("_rain", "_ndvi")
    ).merge(
        lst_df[["date", "grid_id", "z"]],
        on=["date", "grid_id"]
    )

    df.rename(columns={"z": "z_lst"}, inplace=True)

    df["rain_stress"] = (df["z_rain"] < RAIN_Z_THRESHOLD).astype(int)
    df["ndvi_stress"] = (df["z_ndvi"] < NDVI_Z_THRESHOLD).astype(int)
    df["heat_stress"] = (df["z_lst"] > LST_Z_THRESHOLD).astype(int)

    df["stress_state"] = (
        df["rain_stress"] |
        df["ndvi_stress"] |
        df["heat_stress"]
    ).astype(int)

    # detect transitions
    df = df.sort_values(["grid_id", "date"])

    df["stress_start"] = (
        (df["stress_state"] == 1) &
        (df.groupby("grid_id")["stress_state"].shift(1) == 0)
    ).astype(int)

    df["stress_end"] = (
        (df["stress_state"] == 0) &
        (df.groupby("grid_id")["stress_state"].shift(1) == 1)
    ).astype(int)

    return df[[
        "date", "lat", "lon", "grid_id",
        "stress_state", "stress_start", "stress_end"
    ]]
