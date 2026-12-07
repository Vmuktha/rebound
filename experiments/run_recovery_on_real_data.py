import pandas as pd
from layer1_recovery.recovery_engine import run_recovery

# Load basin stress
df = pd.read_csv("data/processed/basin_stress_timeseries.csv")
df["date"] = pd.to_datetime(df["date"])

# Rename to match recovery engine expectations
df = df.rename(columns={"stress_fraction": "stress"})

# Run recovery logic
recovery_df = run_recovery(
    dates=df["date"].values,
    stress=df["stress"].values
)

# Save outputs
recovery_df.to_csv("data/processed/recovery_output.csv", index=False)
print("Recovery analysis completed.")
