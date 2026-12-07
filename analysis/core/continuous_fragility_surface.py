import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor

# =====================================================
# CONFIG
# =====================================================

BASINS = [
    "narmada",
    "mahanadi",
    "sabarmati",
    "godavari",
    "krishna",
    "kaveri"
]

FEATURES = [
    "rdi_ndvi_pct",
    "rdi_lst_pct",
    "rdi_sm_pct",
    "failure_frequency_pct",
    "stress_frequency_pct",
    "true_recovery_duration_pct"
]

FEATURE_X = "rdi_ndvi_pct"
FEATURE_Y = "rdi_sm_pct"

GRID_RES = 60

# =====================================================
# LOAD DATA
# =====================================================

df = pd.read_csv("all_basins_normalized_features.csv")

results = []

# =====================================================
# LOOP BASINS
# =====================================================

for BASIN in BASINS:

    print("\n====================================")
    print("BASIN:", BASIN)
    print("====================================")

    basin_df = df[df["basin"] == BASIN].copy()

    X = basin_df[FEATURES]
    y = basin_df["srri_pct"]

    model = RandomForestRegressor(
        n_estimators=400,
        max_depth=10,
        random_state=42
    )

    model.fit(X, y)

    # -------------------------------------------------
    # Build 2D grid surface (Vectorized Version)
    # -------------------------------------------------

    grid = np.linspace(0, 1, GRID_RES)
    X_grid, Y_grid = np.meshgrid(grid, grid)

    # Create base feature matrix
    base_features = X.mean().to_dict()

    surface_points = []

    for i in range(GRID_RES):
        for j in range(GRID_RES):

            row = base_features.copy()
            row[FEATURE_X] = X_grid[i, j]
            row[FEATURE_Y] = Y_grid[i, j]

            surface_points.append(row)

    surface_df = pd.DataFrame(surface_points)
    Z_pred = model.predict(surface_df)
    Z = Z_pred.reshape(GRID_RES, GRID_RES)

    # -------------------------------------------------
    # Compute derivatives (curvature + interaction)
    # -------------------------------------------------

    dx = np.gradient(Z, axis=0)
    dy = np.gradient(Z, axis=1)

    dxx = np.gradient(dx, axis=0)
    dyy = np.gradient(dy, axis=1)
    dxy = np.gradient(dx, axis=1)

    cutoff = int(0.85 * GRID_RES)

    upper_dxx = dxx[cutoff:, cutoff:]
    upper_dyy = dyy[cutoff:, cutoff:]
    upper_dxy = dxy[cutoff:, cutoff:]

    curvature_strength = (
        np.max(np.abs(upper_dxx)) +
        np.max(np.abs(upper_dyy))
    )

    interaction_strength = np.max(np.abs(upper_dxy))

    print("Curvature Strength:", curvature_strength)
    print("Interaction Strength:", interaction_strength)

    # -------------------------------------------------
    # Save curvature metrics
    # -------------------------------------------------

    results.append({
        "basin": BASIN,
        "curvature_strength": curvature_strength,
        "interaction_strength": interaction_strength
    })

    # -------------------------------------------------
    # SAVE NUMERIC SURFACE FOR STREAMLIT
    # -------------------------------------------------

    surface_save = pd.DataFrame(Z)
    surface_save.to_csv(
        f"analysis/core/surface_{BASIN}.csv",
        index=False
    )

    print("Surface CSV saved.")

    # -------------------------------------------------
    # Save 3D surface plot (backup visualization)
    # -------------------------------------------------

    fig = plt.figure(figsize=(8,6))
    ax = fig.add_subplot(111, projection="3d")
    ax.plot_surface(X_grid, Y_grid, Z, cmap="plasma")

    ax.set_xlabel(FEATURE_X)
    ax.set_ylabel(FEATURE_Y)
    ax.set_zlabel("Predicted SRRI Percentile")
    ax.set_title(f"{BASIN} Continuous Fragility Surface")

    plt.savefig(f"{BASIN}_continuous_fragility_surface.png")
    plt.close()

    print("Surface PNG saved.")

# =====================================================
# SAVE METRICS
# =====================================================

results_df = pd.DataFrame(results)
results_df.to_csv(
    "analysis/core/fragility_geometry_metrics.csv",
    index=False
)

print("\nCurvature + Interaction metrics saved.")