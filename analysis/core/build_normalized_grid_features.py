import pandas as pd
import numpy as np
from layer1_recovery.metrics import aggregate_srri

# ==========================================
# CONFIG
# ==========================================
BASINS = [
    "narmada",
    "mahanadi",
    "sabarmati",
    "godavari",
    "krishna",
    "kaveri"
]

def compute_true_recovery_duration(df):

    df = df.sort_values("date").copy()

    durations = []
    counting = False
    current_duration = 0

    for _, row in df.iterrows():

        # Start recovery episode
        if row.get("stress_end", 0) == 1:
            counting = True
            current_duration = 0
            continue

        if counting:

            # If recovery window active
            if row.get("recovery_window", 0) == 1:

                current_duration += 1

                # If failure occurs → stop episode
                if (
                    row.get("recovery_failure_ndvi", 0) == 1 or
                    row.get("recovery_failure_lst", 0) == 1 or
                    row.get("recovery_failure_sm", 0) == 1
                ):
                    durations.append(current_duration)
                    counting = False
                    current_duration = 0

            else:
                # recovery window ended without failure
                durations.append(current_duration)
                counting = False
                current_duration = 0

    if len(durations) == 0:
        return 0

    return np.mean(durations)

# ==========================================
# BUILD FEATURES
# ==========================================

all_basins = []

for BASIN in BASINS:

    print(f"\nProcessing {BASIN}...")

    df = pd.read_csv(
        f"data/processed/{BASIN}/grid_recovery_full.csv",
        parse_dates=["date"]
    )

    # ------------------------------------------------
    # ANY FAILURE
    # ------------------------------------------------
    df["any_failure"] = (
        (df["recovery_failure_ndvi"] == 1) |
        (df["recovery_failure_lst"] == 1) |
        (df["recovery_failure_sm"] == 1)
    ).astype(int)

    # ------------------------------------------------
    # SYSTEMIC RISK
    # ------------------------------------------------
    df["srri"] = aggregate_srri(df)

    # ------------------------------------------------
    # TRUE RECOVERY DURATION PER GRID
    # ------------------------------------------------
    grid_groups = []

    for grid_id, gdf in df.groupby("grid_id"):

        mean_duration = compute_true_recovery_duration(gdf)

        grid_groups.append({
            "grid_id": grid_id,
            "true_recovery_duration": mean_duration
        })

    duration_df = pd.DataFrame(grid_groups)

    # ------------------------------------------------
    # GRID AGGREGATION
    # ------------------------------------------------
    grid = (
        df.groupby("grid_id")
        .agg({
            "rdi_ndvi": "mean",
            "rdi_lst": "mean",
            "rdi_sm": "mean",
            "srri": "mean",
            "any_failure": "mean",
            "stress_state": "mean"
        })
        .reset_index()
    )

    grid = grid.merge(duration_df, on="grid_id", how="left")

    grid.rename(columns={
        "any_failure": "failure_frequency",
        "stress_state": "stress_frequency"
    }, inplace=True)

    # ------------------------------------------------
    # NORMALIZE
    # ------------------------------------------------
    cols_to_normalize = [
        "rdi_ndvi",
        "rdi_lst",
        "rdi_sm",
        "srri",
        "failure_frequency",
        "stress_frequency",
        "true_recovery_duration"
    ]

    for col in cols_to_normalize:
        grid[col + "_pct"] = grid[col].rank(pct=True)

    # ------------------------------------------------
    # EXTREME FRAGILITY
    # ------------------------------------------------
    threshold = grid["srri_pct"].quantile(0.95)

    grid["extreme_fragility"] = (
        grid["srri_pct"] >= threshold
    ).astype(int)

    print("Extreme grids:", grid["extreme_fragility"].sum())

    grid["basin"] = BASIN

    all_basins.append(grid)

# ------------------------------------------------
# SAVE
# ------------------------------------------------
final = pd.concat(all_basins, ignore_index=True)

final.to_csv("all_basins_normalized_features.csv", index=False)

print("\nNormalized grid features rebuilt with TRUE recovery duration.")
