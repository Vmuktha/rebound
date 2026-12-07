import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor

print("\nBOOTSTRAP AMPLIFICATION STABILITY TEST (Optimized)")
print("="*75)

df = pd.read_csv("all_basins_normalized_features.csv")

BASINS = df["basin"].unique()

FEATURES = [
    "rdi_ndvi_pct",
    "rdi_lst_pct",
    "rdi_sm_pct",
    "failure_frequency_pct",
    "stress_frequency_pct"
]

TARGET = "srri_pct"

N_BOOT = 20  # reduced
GRID_SIZE = 25  # reduced

results = []

for basin in BASINS:

    print(f"\nTesting Basin: {basin}")
    print("-"*60)

    basin_df = df[df["basin"] == basin].copy()

    curvature_values = []

    for i in range(N_BOOT):

        sample_df = basin_df.sample(
            frac=1.0,
            replace=True,
            random_state=i
        )

        X = sample_df[FEATURES]
        y = sample_df[TARGET]

        model = RandomForestRegressor(
            n_estimators=150,
            max_depth=8,
            random_state=42
        )

        model.fit(X, y)

        grid_vals = np.linspace(0, 1, GRID_SIZE)
        surface = np.zeros((GRID_SIZE, GRID_SIZE))

        for ix, ndvi in enumerate(grid_vals):
            for iy, sm in enumerate(grid_vals):

                X_temp = X.copy()
                X_temp["rdi_ndvi_pct"] = ndvi
                X_temp["rdi_sm_pct"] = sm

                surface[ix, iy] = model.predict(X_temp).mean()

        dx = np.gradient(surface, axis=0)
        dy = np.gradient(surface, axis=1)

        dxx = np.gradient(dx, axis=0)
        dyy = np.gradient(dy, axis=1)

        curvature_strength = (
            np.max(np.abs(dxx)) +
            np.max(np.abs(dyy))
        )

        curvature_values.append(curvature_strength)

    curvature_values = np.array(curvature_values)

    mean_curv = np.mean(curvature_values)
    std_curv = np.std(curvature_values)
    cv = std_curv / (mean_curv + 1e-8)

    print(f"Mean Curvature: {mean_curv:.6f}")
    print(f"Std Curvature: {std_curv:.6f}")
    print(f"Coefficient of Variation (CV): {cv:.3f}")

    results.append({
        "basin": basin,
        "mean_curvature": mean_curv,
        "cv": cv
    })

summary = pd.DataFrame(results)

print("\nAMPLIFICATION STABILITY SUMMARY")
print("="*75)
print(summary)
print("\nMean CV:", summary["cv"].mean())
summary.to_csv(
    "analysis/core/bootstrap_amplification_summary.csv",
    index=False
)

print("\nBootstrap amplification summary saved.")