import xarray as xr
import numpy as np
import pandas as pd

# ==========================================================
# CONFIG
# ==========================================================

RAIN_PATH = "data/imd_rainfall/*.nc"

BASINS = {
    "narmada":   {"lat_min":20, "lat_max":24, "lon_min":72, "lon_max":82},
    "mahanadi":  {"lat_min":19, "lat_max":23, "lon_min":82, "lon_max":87},
    "sabarmati": {"lat_min":22, "lat_max":25, "lon_min":72, "lon_max":75},
    "godavari":  {"lat_min":16, "lat_max":22, "lon_min":73, "lon_max":82},
    "krishna":   {"lat_min":14, "lat_max":19, "lon_min":73, "lon_max":80},
    "kaveri":    {"lat_min":10, "lat_max":13, "lon_min":75, "lon_max":80},
}

OUTPUT_FILE = "data/external/spi_basin_monthly_clean.csv"

# ==========================================================
# LOAD IMD RAINFALL
# ==========================================================

print("Loading IMD rainfall...")

ds = xr.open_mfdataset(RAIN_PATH, combine="by_coords")

# Normalize coordinate names safely
rename_dict = {}
for coord in ds.coords:
    if coord.lower() == "time":
        rename_dict[coord] = "time"
    if coord.lower() in ["latitude", "lat"]:
        rename_dict[coord] = "lat"
    if coord.lower() in ["longitude", "lon"]:
        rename_dict[coord] = "lon"

ds = ds.rename(rename_dict)

# Detect rainfall variable
rain_var = None
for var in ds.data_vars:
    if "rain" in var.lower():
        rain_var = var
        break

if rain_var is None:
    raise ValueError("Rainfall variable not found in dataset.")

rain = ds[rain_var]

# ==========================================================
# MONTHLY TOTAL RAINFALL
# ==========================================================

monthly = rain.resample(time="ME").sum()

# Restrict to SRRI time range
monthly = monthly.sel(time=slice("2001-01-01", "2020-12-31"))

results = []

# ==========================================================
# LOOP BASINS
# ==========================================================

for basin, box in BASINS.items():

    print(f"Processing {basin}...")

    basin_rain = monthly.sel(
        lat=slice(box["lat_min"], box["lat_max"]),
        lon=slice(box["lon_min"], box["lon_max"])
    )

    basin_mean = basin_rain.mean(dim=["lat", "lon"])

    df = basin_mean.to_dataframe(name="rainfall").reset_index()

    df["month"] = df["time"].dt.month

    # ------------------------------------------------------
    # SPI-1 (Month-wise climatology)
    # ------------------------------------------------------

    clim1 = (
        df.groupby("month")["rainfall"]
        .agg(mean1="mean", std1="std")
        .reset_index()
    )

    df = df.merge(clim1, on="month", how="left")

    df["spi_1"] = (df["rainfall"] - df["mean1"]) / df["std1"]

    # ------------------------------------------------------
    # Rolling accumulations
    # ------------------------------------------------------

    for window in [3, 6, 12]:

        rain_col = f"rain_{window}"
        spi_col = f"spi_{window}"

        df[rain_col] = df["rainfall"].rolling(window).sum()

        temp = df[["time", "month", rain_col]].copy()

        clim = (
            temp.groupby("month")[rain_col]
            .agg(mean_acc="mean", std_acc="std")
            .reset_index()
        )

        temp = temp.merge(clim, on="month", how="left")

        df[spi_col] = (temp[rain_col] - temp["mean_acc"]) / temp["std_acc"]

    df["basin"] = basin

    results.append(
        df[["time", "basin", "spi_1", "spi_3", "spi_6", "spi_12"]]
    )

# ==========================================================
# SAVE CLEAN SPI
# ==========================================================

final = pd.concat(results, ignore_index=True)

final.to_csv(OUTPUT_FILE, index=False)

print("\nClean SPI file saved:", OUTPUT_FILE)