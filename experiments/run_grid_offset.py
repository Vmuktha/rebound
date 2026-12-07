import pandas as pd
from layer0_stress.offset.stress_offset import run_grid_stress_offset

BASIN = "kaveri"  # change for others

df = pd.read_csv(f"data/processed/{BASIN}/grid_stress.csv", parse_dates=["date"])

df = run_grid_stress_offset(df)

df.to_csv(f"data/processed/{BASIN}/grid_stress_full.csv", index=False)

print("Grid-level stress offset completed.")
