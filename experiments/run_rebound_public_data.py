import pandas as pd
import matplotlib.pyplot as plt

# Layer 0
from layer0_stress.envelopes.stress_engine import run_layer0
from layer0_stress.fusion.multi_indicator_fusion import run_layer0_fusion
from layer0_stress.offset.stress_offset import run_stress_offset_pipeline

# Layer 1
from layer1_recovery.rrm.recovery_reference_model import run_rrm
from layer1_recovery.failure.recovery_failure_detection import run_recovery_failure_detection
from layer1_recovery.debt.recovery_debt_index import compute_recovery_debt


# ===============================
# LOAD DATA
# ===============================

rain = pd.read_csv("data/processed/godavari_rainfall.csv", parse_dates=["date"])
ndvi = pd.read_csv("data/processed/godavari_ndvi.csv", parse_dates=["date"])


# ===============================
# LAYER 0 — STRESS
# ===============================

rain_out, _ = run_layer0(rain)

indicator_outputs = {
    "rainfall": rain_out[["date", "stress_flag"]]
}

stress = run_layer0_fusion(indicator_outputs)
stress = stress.reset_index().rename(columns={"index": "date"})

stress = run_stress_offset_pipeline(stress)


# ===============================
# LAYER 1 — RECOVERY
# ===============================

df = ndvi.merge(stress, on="date", how="left").fillna(0)

df, baseline = run_rrm(df)
df = run_recovery_failure_detection(df)
df = compute_recovery_debt(df, baseline)


# ===============================
# VISUALIZATION (THIS IS IMPORTANT)
# ===============================

fig, ax1 = plt.subplots(figsize=(14, 6))

ax1.plot(df["date"], df["value"], label="NDVI", color="green")
ax1.set_ylabel("NDVI")

stress_dates = df[df["stress_state"] == 1]["date"]

ax1.scatter(
    stress_dates,
    df.loc[df["stress_state"] == 1, "value"],
    color="red",
    s=30,
    label="Stress (Layer 0)",
    zorder=5
)


ax2 = ax1.twinx()
ax2.plot(df["date"], df["recovery_debt_index"], color="black", label="Recovery Debt")
ax2.set_ylabel("Recovery Debt Index")

plt.title("REBOUND — Stress, Recovery, and Debt (Godavari Basin)")
fig.legend(loc="upper right")
plt.tight_layout()
plt.show()
