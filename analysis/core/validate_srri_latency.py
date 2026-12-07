import pandas as pd
import numpy as np
from scipy.stats import pearsonr, spearmanr

# ----------------------------------------
# LOAD DATA
# ----------------------------------------

df = pd.read_csv("all_basins_normalized_features.csv")

print("\nSRRI vs RECOVERY LATENCY (STRUCTURAL TEST)")
print("=" * 60)

for basin in df["basin"].unique():

    print("\n====================================")
    print("BASIN:", basin)
    print("====================================")

    basin_df = df[df["basin"] == basin].copy()

    srri = basin_df["srri"]
    latency = basin_df["true_recovery_duration"]

    # ----------------------------------------
    # 1️⃣ Continuous Correlation
    # ----------------------------------------

    pearson_corr, pearson_p = pearsonr(srri, latency)
    spearman_corr, spearman_p = spearmanr(srri, latency)

    print("\nContinuous Correlation:")
    print(f"Pearson r = {pearson_corr:.3f} (p={pearson_p:.5f})")
    print(f"Spearman ρ = {spearman_corr:.3f} (p={spearman_p:.5f})")

    # ----------------------------------------
    # 2️⃣ Top vs Bottom Decile Comparison
    # ----------------------------------------

    top_threshold = basin_df["srri"].quantile(0.9)
    bottom_threshold = basin_df["srri"].quantile(0.1)

    top_latency = basin_df[basin_df["srri"] >= top_threshold]["true_recovery_duration"].mean()
    bottom_latency = basin_df[basin_df["srri"] <= bottom_threshold]["true_recovery_duration"].mean()

    print("\nTop vs Bottom SRRI:")
    print("Mean latency (top 10% SRRI):", round(top_latency, 3))
    print("Mean latency (bottom 10% SRRI):", round(bottom_latency, 3))

    if top_latency > bottom_latency:
        print("✔ Structural alignment: Higher SRRI → Longer recovery")
    else:
        print("⚠ No clear monotonic increase")