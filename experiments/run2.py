import pandas as pd
from layer1_recovery.rrm.recovery_reference_model import run_rrm
from layer1_recovery.debt.recovery_debt_index import compute_recovery_debt
from layer1_recovery.failure.recovery_failure_detection import run_recovery_failure_detection

# ===============================
# CONFIG
# ===============================
BASIN = "sabarmati"  # change basin here

# ===============================
# LOAD DATA
# ===============================
stress_df = pd.read_csv(
    f"data/processed/{BASIN}/grid_stress_full.csv",
    parse_dates=["date"]
)

ndvi_df = pd.read_csv(
    f"data/preprocessed/{BASIN}/{BASIN}_monthly_ndvi_preprocessed.csv",
    parse_dates=["date"]
)

lst_df = pd.read_csv(
    f"data/preprocessed/{BASIN}/{BASIN}_monthly_lst_preprocessed.csv",
    parse_dates=["date"]
)

sm_df = pd.read_csv(
    f"data/preprocessed/{BASIN}/{BASIN}_monthly_soil_moisture_preprocessed.csv",
    parse_dates=["date"]
)

# ===============================
# CREATE GRID ID
# ===============================
for df_ in [stress_df, ndvi_df, lst_df, sm_df]:
    df_["grid_id"] = df_["lat"].astype(str) + "_" + df_["lon"].astype(str)

# ===============================
# MERGE ALL INDICATORS
# ===============================
df = stress_df.merge(
    ndvi_df[["date", "grid_id", "ndvi"]],
    on=["date", "grid_id"],
    how="left"
)

df = df.merge(
    lst_df[["date", "grid_id", "lst"]],
    on=["date", "grid_id"],
    how="left"
)

df = df.merge(
    sm_df[["date", "grid_id", "soil_moisture"]],
    on=["date", "grid_id"],
    how="left"
)

print("Total rows:", len(df))
print("Unique grids:", df["grid_id"].nunique())

# ===============================
# GRID LOOP
# ===============================
results = []

for grid_id, gdf in df.groupby("grid_id"):

    gdf = gdf.sort_values("date").reset_index(drop=True)

    if len(gdf) < 24:
        continue

    merged = gdf.copy()

    # =====================================
    # 1️⃣ NDVI RECOVERY
    # =====================================
    ndvi_input = gdf[[
        "date",
        "stress_state",
        "stress_start",
        "stress_end",
        "recovery_window",
        "ndvi"
    ]].copy()

    ndvi_input["value"] = ndvi_input["ndvi"]
    ndvi_input = ndvi_input.drop(columns=["ndvi"])

    rrm_output = run_rrm(ndvi_input)
    if rrm_output is None:
        continue

    ndvi_out, baseline_ndvi = rrm_output
    ndvi_out = compute_recovery_debt(ndvi_out, baseline_ndvi)
    ndvi_out = run_recovery_failure_detection(ndvi_out)

    merged["rdi_ndvi"] = ndvi_out["recovery_debt_index"]
    merged["recovery_failure_ndvi"] = ndvi_out["recovery_failure"]

    # =====================================
    # 2️⃣ LST RECOVERY
    # =====================================
    lst_input = gdf[[
        "date",
        "stress_state",
        "stress_start",
        "stress_end",
        "recovery_window",
        "lst"
    ]].copy()

    lst_input["value"] = lst_input["lst"]
    lst_input = lst_input.drop(columns=["lst"])

    rrm_output = run_rrm(lst_input)
    if rrm_output is None:
        continue

    lst_out, baseline_lst = rrm_output
    lst_out = compute_recovery_debt(lst_out, baseline_lst)
    lst_out = run_recovery_failure_detection(lst_out)

    merged["rdi_lst"] = lst_out["recovery_debt_index"]
    merged["recovery_failure_lst"] = lst_out["recovery_failure"]

    # =====================================
    # 3️⃣ SOIL MOISTURE RECOVERY
    # =====================================
    sm_input = gdf[[
        "date",
        "stress_state",
        "stress_start",
        "stress_end",
        "recovery_window",
        "soil_moisture"
    ]].copy()

    sm_input["value"] = sm_input["soil_moisture"]
    sm_input = sm_input.drop(columns=["soil_moisture"])

    rrm_output = run_rrm(sm_input)
    if rrm_output is None:
        continue

    sm_out, baseline_sm = rrm_output
    sm_out = compute_recovery_debt(sm_out, baseline_sm)
    sm_out = run_recovery_failure_detection(sm_out)

    merged["rdi_sm"] = sm_out["recovery_debt_index"]
    merged["recovery_failure_sm"] = sm_out["recovery_failure"]

    results.append(merged)

# ===============================
# SAVE
# ===============================
if len(results) == 0:
    print("No valid grids processed.")
else:
    final_df = pd.concat(results, ignore_index=True)

    final_df.to_csv(
        f"data/processed/{BASIN}/grid_recovery_full.csv",
        index=False
    )

    print("Grid-level 3-response recovery completed.")
