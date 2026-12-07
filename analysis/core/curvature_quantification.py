import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor

# ==========================================
# CONFIG
# ==========================================

BASINS = ["narmada", "mahanadi", "sabarmati",
          "godavari", "krishna", "kaveri"]

FEATURES = [
    "rdi_ndvi_pct",
    "rdi_lst_pct",
    "rdi_sm_pct",
    "failure_frequency_pct",
    "stress_frequency_pct",
    "srri_pct",
    "true_recovery_duration_pct"
]

TARGET = "srri_pct"

GRID_RES = 60
UPPER_PERCENTILE = 0.9

# ==========================================
# LOAD DATA
# ==========================================

df = pd.read_csv("all_basins_normalized_features.csv")

results = []

print("\nCURVATURE + INTERACTION QUANTIFICATION")
print("="*60)

for basin in BASINS:

    print(f"\nProcessing {basin}...")

    basin_df = df[df["basin"] == basin].copy()

    X = basin_df[FEATURES]
    y = basin_df[TARGET]

    model = RandomForestRegressor(
        n_estimators=400,
        max_depth=8,
        random_state=42
    )

    model.fit(X, y)

    # ------------------------------------------
    # Build NDVI-SM grid
    # ------------------------------------------

    grid_vals = np.linspace(0, 1, GRID_RES)
    surface = np.zeros((GRID_RES, GRID_RES))

    for i, ndvi in enumerate(grid_vals):
        for j, sm in enumerate(grid_vals):

            temp = X.copy()
            temp["rdi_ndvi_pct"] = ndvi
            temp["rdi_sm_pct"] = sm

            surface[i, j] = model.predict(temp).mean()

    # ------------------------------------------
    # Derivatives
    # ------------------------------------------

    dx = np.gradient(surface, axis=0)
    dy = np.gradient(surface, axis=1)

    dxx = np.gradient(dx, axis=0)
    dyy = np.gradient(dy, axis=1)
    dxy = np.gradient(dx, axis=1)

    # ------------------------------------------
    # Focus on upper risk zone
    # ------------------------------------------

    idx = int(UPPER_PERCENTILE * GRID_RES)

    curvature_strength = (
        np.max(np.abs(dxx[idx:, idx:])) +
        np.max(np.abs(dyy[idx:, idx:]))
    )

    interaction_strength = np.max(np.abs(dxy[idx:, idx:]))

    print("Curvature Strength:", curvature_strength)
    print("Interaction Strength:", interaction_strength)

    results.append({
        "basin": basin,
        "curvature_strength": curvature_strength,
        "interaction_strength": interaction_strength
    })

# ==========================================
# SAVE
# ==========================================

results_df = pd.DataFrame(results)
results_df.to_csv("curvature_interaction_metrics.csv", index=False)

print("\nSaved: curvature_interaction_metrics.csv")