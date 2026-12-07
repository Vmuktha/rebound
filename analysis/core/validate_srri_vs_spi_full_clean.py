import pandas as pd
import numpy as np
from scipy.stats import pearsonr
from sklearn.metrics import roc_auc_score

# ==========================================================
# CONFIG
# ==========================================================

BASINS = [
    "narmada",
    "mahanadi",
    "sabarmati",
    "godavari",
    "krishna",
    "kaveri"
]

SPI_FILE = "data/external/spi_basin_monthly_clean.csv"

# ==========================================================
# LOAD SPI
# ==========================================================

spi = pd.read_csv(SPI_FILE, parse_dates=["time"])
spi = spi.rename(columns={"time": "date"})

print("\nSRRI vs SPI – FULL CLEAN VALIDATION")
print("=" * 60)

# ==========================================================
# LOOP BASINS
# ==========================================================

for BASIN in BASINS:

    print(f"\nBASIN: {BASIN}")
    print("-" * 50)

    # ------------------------------------------------------
    # Load SRRI
    # ------------------------------------------------------

    df = pd.read_csv(
        f"data/processed/{BASIN}/grid_recovery_full.csv",
        parse_dates=["date"]
    )

    df["srri"] = (
        df["rdi_ndvi"] +
        df["rdi_lst"] +
        df["rdi_sm"]
    ) / 3.0

    srri_monthly = (
        df.groupby(pd.Grouper(key="date", freq="ME"))["srri"]
          .mean()
          .reset_index()
    )

    # ------------------------------------------------------
    # Merge SPI
    # ------------------------------------------------------

    spi_basin = spi[spi["basin"] == BASIN]

    merged = pd.merge(
        srri_monthly,
        spi_basin,
        on="date",
        how="inner"
    ).dropna()

    if len(merged) < 24:
        print("Not enough data")
        continue

    # ======================================================
    # 1️⃣ SAME-MONTH CORRELATION
    # ======================================================

    print("\nSame-Month Correlation:")

    for scale in ["spi_1", "spi_3", "spi_6", "spi_12"]:

        if scale not in merged.columns:
            continue

        corr, p = pearsonr(merged["srri"], -merged[scale])

        print(f"{scale}: r={corr:.3f} (p={p:.5f})")

    # ======================================================
    # 2️⃣ SPI LEADS SRRI (Lagged Test)
    # ======================================================

    print("\nSPI Leading (3-month lead test):")

    for scale in ["spi_3", "spi_6", "spi_12"]:

        if scale not in merged.columns:
            continue

        shifted_spi = merged[scale].shift(3)

        valid = merged[["srri"]].copy()
        valid["spi_shift"] = shifted_spi

        valid = valid.dropna()

        if len(valid) < 12:
            continue

        corr, p = pearsonr(valid["srri"], -valid["spi_shift"])

        print(f"{scale} lead-3: r={corr:.3f} (p={p:.5f})")

    # ======================================================
    # 3️⃣ EXTREME DROUGHT PREDICTION
    # ======================================================

    print("\nExtreme SPI Prediction (SPI < -1):")

    for scale in ["spi_3", "spi_6", "spi_12"]:

        if scale not in merged.columns:
            continue

        merged["spi_severe"] = (merged[scale] < -1).astype(int)

        if merged["spi_severe"].sum() < 5:
            print(f"{scale}: insufficient severe cases")
            continue

        auc = roc_auc_score(
            merged["spi_severe"],
            merged["srri"]
        )

        print(f"{scale}: ROC-AUC={auc:.3f}")