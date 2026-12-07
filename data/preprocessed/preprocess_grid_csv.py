import pandas as pd
import json
import numpy as np
import os

# ===============================
# CONFIG
# ===============================
BASIN = "sabarmati"

INPUT_FILE = "data/raw/sabarmati/sabarmati_monthly_chirps_grid.csv"
INDICATOR = "rainfall"   # change per dataset

OUTPUT_DIR = f"data/preprocessed/{BASIN}"

# ===============================
# GEOMETRY PARSER
# ===============================
def extract_lat_lon(geo_str):
    try:
        g = json.loads(geo_str)
        geom_type = g["type"]
        coords = g["coordinates"]

        if geom_type == "Point":
            lon, lat = coords
            return lat, lon

        if geom_type == "Polygon":
            ring = coords[0]
            lats = [pt[1] for pt in ring]
            lons = [pt[0] for pt in ring]
            return np.mean(lats), np.mean(lons)

    except Exception:
        return np.nan, np.nan

# ===============================
# PREPROCESS FUNCTION
# ===============================
def preprocess():

    print(f"\nProcessing: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE, parse_dates=["date"])

    # Geometry → lat/lon
    latlon = df[".geo"].apply(extract_lat_lon)
    df["lat"] = latlon.apply(lambda x: x[0])
    df["lon"] = latlon.apply(lambda x: x[1])

    df = df.dropna(subset=["lat", "lon"])
    df = df.sort_values("date").reset_index(drop=True)

    # Rename mean → indicator name
    # If indicator already exists, drop it (avoid duplicates)
    if INDICATOR in df.columns:
        df.drop(columns=[INDICATOR], inplace=True)

# Rename mean → indicator
    if "mean" in df.columns:
        df.rename(columns={"mean": INDICATOR}, inplace=True)

    keep_cols = ["date", "lat", "lon", INDICATOR]
    df = df[keep_cols]

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    out_path = f"{OUTPUT_DIR}/{BASIN}_monthly_{INDICATOR}_preprocessed.csv"
    df.to_csv(out_path, index=False)

    print(f"Saved → {out_path}")
    print(f"Rows: {len(df)}")
    print(df.head())

# ===============================
if __name__ == "__main__":
    preprocess()
