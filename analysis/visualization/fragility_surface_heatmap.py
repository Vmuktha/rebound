import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor

print("\nFRAGILITY SURFACE HEATMAPS")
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

GRID_SIZE = 50

for basin in df["basin"].unique():

    print(f"Processing {basin}...")

    basin_df = df[df["basin"] == basin]

    X = basin_df[FEATURES]
    y = basin_df["srri_pct"]

    model = RandomForestRegressor(
        n_estimators=300,
        max_depth=10,
        random_state=42
    )
    model.fit(X, y)

    grid = np.linspace(0, 1, GRID_SIZE)
    surface = np.zeros((GRID_SIZE, GRID_SIZE))

    for i, ndvi in enumerate(grid):
        for j, sm in enumerate(grid):

            temp = X.copy()
            temp["rdi_ndvi_pct"] = ndvi
            temp["rdi_sm_pct"] = sm

            surface[i, j] = model.predict(temp).mean()

    plt.figure(figsize=(6,5))
    plt.imshow(surface, origin="lower", extent=[0,1,0,1])
    plt.colorbar(label="Predicted SRRI")
    plt.xlabel("NDVI Percentile")
    plt.ylabel("Soil Moisture Percentile")
    plt.title(f"{basin.upper()} Fragility Surface")
    plt.tight_layout()
    plt.savefig(f"surface_{basin}.png")
    plt.close()

print("\nFragility heatmaps saved.")