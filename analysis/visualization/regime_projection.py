import pandas as pd
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

print("\nREGIME PROJECTION VISUALIZATION")
print("="*70)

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

    print(f"Processing {basin}...")

    basin_df = df[df["basin"] == basin]

    X = basin_df[FEATURES]

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    kmeans = KMeans(n_clusters=2, random_state=42)
    clusters = kmeans.fit_predict(X_scaled)

    pca = PCA(n_components=2)
    components = pca.fit_transform(X_scaled)

    plt.figure(figsize=(6,5))
    plt.scatter(components[:,0], components[:,1], c=clusters, s=5)
    plt.title(f"{basin.upper()} Structural Regimes")
    plt.xlabel("PC1")
    plt.ylabel("PC2")
    plt.tight_layout()
    plt.savefig(f"regime_{basin}.png")
    plt.close()

print("\nRegime projections saved.")