import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor

print("\nCOMPOUND TIPPING INTERACTION TEST")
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

SHIFT = 0.10

for basin in df["basin"].unique():

    print(f"\nProcessing Basin: {basin}")
    print("-"*60)

    basin_df = df[df["basin"] == basin].copy()

    X = basin_df[FEATURES]
    y = basin_df["srri_pct"]

    model = RandomForestRegressor(
        n_estimators=300,
        max_depth=10,
        random_state=42
    )

    model.fit(X, y)

    baseline = model.predict(X).mean()

    # Independent NDVI degradation
    X_ndvi = X.copy()
    X_ndvi["rdi_ndvi_pct"] = np.clip(
        X_ndvi["rdi_ndvi_pct"] + SHIFT, 0, 1
    )
    ndvi_effect = model.predict(X_ndvi).mean() - baseline

    # Independent SM degradation
    X_sm = X.copy()
    X_sm["rdi_sm_pct"] = np.clip(
        X_sm["rdi_sm_pct"] + SHIFT, 0, 1
    )
    sm_effect = model.predict(X_sm).mean() - baseline

    # Compound degradation
    X_comp = X.copy()
    X_comp["rdi_ndvi_pct"] = np.clip(
        X_comp["rdi_ndvi_pct"] + SHIFT, 0, 1
    )
    X_comp["rdi_sm_pct"] = np.clip(
        X_comp["rdi_sm_pct"] + SHIFT, 0, 1
    )

    comp_effect = model.predict(X_comp).mean() - baseline

    interaction_amplification = comp_effect - (ndvi_effect + sm_effect)

    print(f"NDVI Effect: {ndvi_effect:.4f}")
    print(f"Soil Moisture Effect: {sm_effect:.4f}")
    print(f"Compound Effect: {comp_effect:.4f}")
    print(f"Interaction Amplification: {interaction_amplification:.4f}")