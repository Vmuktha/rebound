import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor

print("\nINTERVENTION SIMULATION – STRUCTURAL ELASTICITY")
print("="*80)

df = pd.read_csv("all_basins_normalized_features.csv")

FEATURES = [
    "rdi_ndvi_pct",
    "rdi_lst_pct",
    "rdi_sm_pct",
    "failure_frequency_pct",
    "stress_frequency_pct",
    "true_recovery_duration_pct"
]

INTERVENTION_SHIFT = 0.10
THRESHOLD = 0.7

summary_results = []

for basin in df["basin"].unique():

    print(f"\nProcessing Basin: {basin}")
    print("-"*65)

    basin_df = df[df["basin"] == basin].copy()

    X = basin_df[FEATURES]
    y = basin_df["srri_pct"]

    model = RandomForestRegressor(
        n_estimators=300,
        max_depth=10,
        random_state=42
    )

    model.fit(X, y)

    baseline_pred = model.predict(X)

    basin_df["baseline_pred"] = baseline_pred

    high_mask = baseline_pred >= THRESHOLD

    high_count = high_mask.sum()
    high_rate = high_mask.mean()

    print(f"Baseline High Fragility Rate: {high_rate:.3f}")
    print(f"High Fragility Grid Count: {high_count}")

    if high_count == 0:
        print("No high fragility grids detected.")
        continue

    # Apply targeted structural reduction ONLY to high-risk grids
    X_new = X.copy()

    for col in ["rdi_ndvi_pct", "rdi_lst_pct", "rdi_sm_pct",
                "failure_frequency_pct", "stress_frequency_pct"]:
        X_new.loc[high_mask, col] = np.clip(
            X_new.loc[high_mask, col] - INTERVENTION_SHIFT,
            0, 1
        )

    new_pred = model.predict(X_new)

    basin_df["new_pred"] = new_pred

    new_high_mask = new_pred >= THRESHOLD

    escape_mask = high_mask & (~new_high_mask)

    escape_rate = escape_mask.sum() / high_count

    mean_drop = (
        basin_df.loc[high_mask, "baseline_pred"].mean()
        - basin_df.loc[high_mask, "new_pred"].mean()
    )

    leverage_score = escape_rate / INTERVENTION_SHIFT

    print(f"Escape Rate from High Fragility: {escape_rate:.3f}")
    print(f"Mean SRRI Drop (High Grids): {mean_drop:.3f}")
    print(f"Leverage Score: {leverage_score:.3f}")

    summary_results.append({
        "basin": basin,
        "baseline_rate": high_rate,
        "escape_rate": escape_rate,
        "mean_srri_drop": mean_drop,
        "leverage_score": leverage_score
    })

print("\nINTERVENTION ELASTICITY SUMMARY")
print("="*80)

summary_df = pd.DataFrame(summary_results)
print(summary_df)

summary_df.to_csv(
    "analysis/intervention/intervention_elasticity_summary.csv",
    index=False
)
print("\nMean Escape Rate:", summary_df["escape_rate"].mean())
print("Mean Leverage Score:", summary_df["leverage_score"].mean())