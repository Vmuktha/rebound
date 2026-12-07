import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score

print("\nGRID FRAGILITY CLUSTERING – REFINED")
print("="*75)

df = pd.read_csv("all_basins_normalized_features.csv")

FEATURES = [
    "rdi_ndvi_pct",
    "rdi_lst_pct",
    "rdi_sm_pct",
    "failure_frequency_pct",
    "stress_frequency_pct",
    "true_recovery_duration_pct"
]

for basin in df["basin"].unique():

    print(f"\nProcessing Basin: {basin}")
    print("-"*60)

    basin_df = df[df["basin"] == basin].copy()

    X = basin_df[FEATURES]

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    best_k = None
    best_score = -1

    # Try cluster counts 2 to 5
    for k in range(2, 6):
        kmeans = KMeans(n_clusters=k, random_state=42)
        labels = kmeans.fit_predict(X_scaled)
        score = silhouette_score(X_scaled, labels)

        print(f"k={k}, Silhouette Score={score:.3f}")

        if score > best_score:
            best_score = score
            best_k = k

    print(f"\nOptimal k selected: {best_k}")
    print(f"Best Silhouette Score: {best_score:.3f}")

    # Fit final model
    kmeans = KMeans(n_clusters=best_k, random_state=42)
    basin_df["cluster"] = kmeans.fit_predict(X_scaled)

    # Regime characterization
    cluster_profile = basin_df.groupby("cluster").agg({
        "srri_pct": "mean",
        "rdi_ndvi_pct": "mean",
        "rdi_lst_pct": "mean",
        "rdi_sm_pct": "mean",
        "failure_frequency_pct": "mean",
        "stress_frequency_pct": "mean",
        "true_recovery_duration_pct": "mean"
    })

    print("\nCluster Structural Profiles:")
    print(cluster_profile)

print("\nRefined Clustering Complete.")