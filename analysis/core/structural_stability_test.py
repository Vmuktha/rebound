import pandas as pd
import numpy as np

print("\nSTRUCTURAL STABILITY TEST (Gaussian Perturbation)")
print("="*70)

df = pd.read_csv("all_basins_normalized_features.csv")

FEATURES = [
    "rdi_ndvi_pct",
    "rdi_lst_pct",
    "rdi_sm_pct",
    "failure_frequency_pct",
    "stress_frequency_pct"
]

N_PERTURB = 200
NOISE_STD = 0.02  # 2% perturbation

results = []

for basin in df["basin"].unique():

    print(f"\nTesting Basin: {basin}")
    print("-"*50)

    basin_df = df[df["basin"] == basin].copy()

    original = basin_df["extreme_fragility"].values
    flip_rates = []

    for i in range(N_PERTURB):

        perturbed = basin_df.copy()

        noise = np.random.normal(
            0,
            NOISE_STD,
            size=(len(perturbed), len(FEATURES))
        )

        perturbed[FEATURES] = np.clip(
            perturbed[FEATURES] + noise,
            0,
            1
        )

        # recompute fragility proxy
        srri_recomputed = (
            perturbed["rdi_ndvi_pct"] +
            perturbed["rdi_lst_pct"] +
            perturbed["rdi_sm_pct"]
        ) / 3

        threshold = np.quantile(srri_recomputed, 0.95)
        extreme_new = (srri_recomputed >= threshold).astype(int)

        flip = np.mean(extreme_new != original)
        flip_rates.append(flip)

    mean_flip = np.mean(flip_rates)
    stability_score = 1 - mean_flip

    print(f"Mean Flip Rate: {mean_flip:.4f}")
    print(f"Structural Stability Score (SSS): {stability_score:.4f}")

    results.append({
        "basin": basin,
        "mean_flip_rate": mean_flip,
        "SSS": stability_score
    })

summary = pd.DataFrame(results)

print("\nOVERALL STABILITY SUMMARY")
print("="*70)
print(summary)
print("\nMean SSS:", summary["SSS"].mean())

# 🔥 SAVE FOR STREAMLIT
summary.to_csv(
    "analysis/core/structural_stability_summary.csv",
    index=False
)

print("\nStructural stability summary saved.")