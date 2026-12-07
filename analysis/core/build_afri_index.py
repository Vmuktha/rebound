import pandas as pd
import numpy as np

# ==========================================
# LOAD DATA
# ==========================================

features = pd.read_csv("all_basins_normalized_features.csv")
curv_df = pd.read_csv("curvature_interaction_metrics.csv")

print("\nBUILDING AFRI INDEX")
print("="*50)

results = []

for basin in features["basin"].unique():

    print(f"\nProcessing {basin}...")

    basin_df = features[features["basin"] == basin].copy()

    # ------------------------------------------
    # Get basin curvature κ_b
    # ------------------------------------------

    κ_b = curv_df[curv_df["basin"] == basin]["curvature_strength"].values[0]

    print("Curvature κ_b:", κ_b)

    # ------------------------------------------
    # Regime Elasticity λ_r
    # ------------------------------------------

    # Mean extreme fragility probability per grid cluster
    # If no clusters, fallback to failure frequency percentile

    if "cluster" in basin_df.columns:
        cluster_probs = (
            basin_df.groupby("cluster")["extreme_fragility"]
            .mean()
            .to_dict()
        )
        basin_df["lambda_r"] = basin_df["cluster"].map(cluster_probs)
    else:
        basin_df["lambda_r"] = basin_df["failure_frequency_pct"]

    # ------------------------------------------
    # Composite RDI contribution
    # ------------------------------------------

    rdi_component = (
        basin_df["rdi_ndvi_pct"] +
        basin_df["rdi_lst_pct"] +
        basin_df["rdi_sm_pct"]
    ) / 3.0

    # ------------------------------------------
    # AFRI
    # ------------------------------------------

    basin_df["afri"] = basin_df["lambda_r"] * κ_b * rdi_component

    print("AFRI summary:")
    print(basin_df["afri"].describe())

    results.append(basin_df)

# ==========================================
# SAVE
# ==========================================

final = pd.concat(results, ignore_index=True)
final.to_csv("afri_per_basin.csv", index=False)

print("\nSaved: afri_per_basin.csv")