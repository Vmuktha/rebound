import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from layer0_stress.envelopes.stress_engine import run_layer0

# ===============================
# STEP 1: GENERATE SYNTHETIC DATA
# ===============================

np.random.seed(42)

dates = pd.date_range("2001-01-01", "2020-12-01", freq="MS")
n = len(dates)

# baseline seasonal cycle
seasonal = 0.5 * np.sin(2 * np.pi * dates.month.to_numpy() / 12)
noise = np.random.normal(0, 0.3, n)
values = seasonal + noise


# inject drought: persistent negative anomaly
drought_start = "2008-06-01"
drought_end = "2009-12-01"

mask = (dates >= drought_start) & (dates <= drought_end)
values[mask] -= 1.8  # strong drought signal

df = pd.DataFrame({
    "date": dates,
    "value": values
})

# ===============================
# STEP 2: RUN LAYER 0
# ===============================

df_out, envelopes = run_layer0(df)

# ===============================
# STEP 3: SANITY CHECK PRINTS
# ===============================

print("Stress detected months:")
print(df_out[df_out["stress_state"] == 1][["date", "value"]].head())

# ===============================
# STEP 4: VISUALIZATION
# ===============================

plt.figure(figsize=(14, 6))

plt.plot(df_out["date"], df_out["value"], label="Synthetic Indicator", color="black")

# highlight stress periods
stress_mask = df_out["stress_state"] == 1
plt.scatter(
    df_out.loc[stress_mask, "date"],
    df_out.loc[stress_mask, "value"],
    color="red",
    label="Detected Stress",
    zorder=3
)

# mark true drought window
plt.axvspan(
    pd.to_datetime(drought_start),
    pd.to_datetime(drought_end),
    color="orange",
    alpha=0.2,
    label="True Drought"
)

plt.title("Layer 0 Stress Detection — Synthetic Validation")
plt.xlabel("Time")
plt.ylabel("Indicator Value")
plt.legend()
plt.tight_layout()
plt.show()
