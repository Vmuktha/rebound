import pandas as pd

BASIN = "godavari"

df = pd.read_csv(
    f"data/processed/{BASIN}/grid_recovery_full.csv",
    parse_dates=["date"]
)

# Basin-level monthly mean RDI
basin_ts = (
    df.groupby("date")[["rdi_ndvi", "rdi_lst", "rdi_sm"]]
    .mean()
    .reset_index()
)

basin_ts.to_csv(
    f"data/processed/{BASIN}/basin_recovery_summary.csv",
    index=False
)

print("Basin recovery summary saved.")
