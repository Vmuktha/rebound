import pandas as pd
import numpy as np

# ==========================================
# CONFIG
# ==========================================

BASINS = [
    "narmada",
    "mahanadi",
    "sabarmati",
    "godavari",
    "krishna",
    "kaveri"
]

SPI_FILE = "data/external/spi_basin_monthly_clean.csv"

print("\nBUILDING SPI ML DATASET")
print("="*60)

spi = pd.read_csv(SPI_FILE, parse_dates=["time"])
spi = spi.rename(columns={"time": "date"})

all_rows = []

for basin in BASINS:

    print(f"Processing {basin}...")

    # -----------------------------
    # Load grid data
    # -----------------------------
    df = pd.read_csv(
        f"data/processed/{basin}/grid_recovery_full.csv",
        parse_dates=["date"]
    )

    # Monthly aggregation (basin-level)
    df["srri"] = (
        df["rdi_ndvi"] +
        df["rdi_lst"] +
        df["rdi_sm"]
    ) / 3.0

    monthly = (
        df.groupby(pd.Grouper(key="date", freq="ME"))
          .agg({
              "rdi_ndvi": "mean",
              "rdi_lst": "mean",
              "rdi_sm": "mean",
              "srri": "mean",
              "stress_state": "mean",
          })
          .reset_index()
    )

    monthly["basin"] = basin

    # Merge SPI
    spi_basin = spi[spi["basin"] == basin]

    merged = pd.merge(
        monthly,
        spi_basin,
        on=["date", "basin"],
        how="inner"
    ).dropna()

    # Define SPI severe target
    merged["spi_severe"] = (merged["spi_6"] < -1).astype(int)

    all_rows.append(merged)

final = pd.concat(all_rows, ignore_index=True)

final.to_csv("spi_ml_dataset.csv", index=False)

print("\nSPI ML dataset saved.")
print("Shape:", final.shape)