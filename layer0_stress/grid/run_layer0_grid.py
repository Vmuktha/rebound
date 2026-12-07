import pandas as pd
import numpy as np
from layer0_stress.grid.stress_metrics import (
    align_indicator_zscore,
    classify_stress,
    compute_zscore,
)

BASIN = "sabarmati"  # change basin

def load(path, value_col):
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    df = df.rename(columns={value_col: "value"})
    return df

# Load data
rain = load(f"data/preprocessed/{BASIN}/{BASIN}_monthly_rainfall_preprocessed.csv", "rainfall")
ndvi = load(f"data/preprocessed/{BASIN}/{BASIN}_monthly_ndvi_preprocessed.csv", "ndvi")
lst  = load(f"data/preprocessed/{BASIN}/{BASIN}_monthly_lst_preprocessed.csv", "lst")
sm   = load(f"data/preprocessed/{BASIN}/{BASIN}_monthly_soil_moisture_preprocessed.csv", "soil_moisture")

# Compute z-scores
rain = compute_zscore(rain)
ndvi = compute_zscore(ndvi)
lst  = compute_zscore(lst)
sm   = compute_zscore(sm)

# Align direction (higher = more stress)
rain["z_star"] = align_indicator_zscore(rain["z"], "rainfall")
ndvi["z_star"] = align_indicator_zscore(ndvi["z"], "ndvi")
sm["z_star"]   = align_indicator_zscore(sm["z"], "soil_moisture")
lst["z_star"]  = align_indicator_zscore(lst["z"], "lst")

# Merge
df = rain[["date","lat","lon","z_star"]].rename(columns={"z_star":"z_rain"})
df = df.merge(ndvi[["date","lat","lon","z_star"]].rename(columns={"z_star":"z_ndvi"}), on=["date","lat","lon"])
df = df.merge(lst[["date","lat","lon","z_star"]].rename(columns={"z_star":"z_lst"}), on=["date","lat","lon"])
df = df.merge(sm[["date","lat","lon","z_star"]].rename(columns={"z_star":"z_sm"}), on=["date","lat","lon"])

# Composite Stress Index
df["CSI"] = df[["z_rain","z_ndvi","z_lst","z_sm"]].mean(axis=1)

# Basin-adaptive threshold
STRESS_Z_THRESHOLD = 1.0   # change to 1.5 if you want stricter drought

df["stress_state"] = classify_stress(df["CSI"], STRESS_Z_THRESHOLD)
df_out = df[["date","lat","lon","CSI","stress_state"]]

df_out.to_csv(f"data/processed/{BASIN}/grid_stress.csv", index=False)

print("Layer 0 stress computed.")
