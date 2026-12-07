import pandas as pd
import matplotlib.pyplot as plt

# ===============================
# LOAD OUTPUT
# ===============================

df = pd.read_csv(
    "outputs/kaveri_recovery_analysis.csv",
    parse_dates=["date"]
)

# ===============================
# PLOT
# ===============================

fig, ax1 = plt.subplots(figsize=(15, 6))

# NDVI (response)
ax1.plot(
    df["date"],
    df["value"],
    color="green",
    linewidth=1.5,
    label="NDVI"
)
ax1.set_ylabel("NDVI")

# Stress window (Layer 0 output)
ax1.fill_between(
    df["date"],
    0,
    1,
    where=df["recovery_window"] == 1,
    color="red",
    alpha=0.18,
    transform=ax1.get_xaxis_transform(),
    label="Stress Window"
)

# Recovery envelope hits
ax1.scatter(
    df[df["in_recovery_envelope"] == 1]["date"],
    df[df["in_recovery_envelope"] == 1]["value"],
    s=12,
    color="blue",
    label="Inside Recovery Envelope"
)

# Recovery debt (Layer 1 debt)
ax2 = ax1.twinx()
ax2.plot(
    df["date"],
    df["recovery_debt_index"],
    color="black",
    linewidth=1.3,
    label="Recovery Debt Index"
)
ax2.set_ylabel("Recovery Debt Index")

# Legends & title
fig.legend(loc="upper left")
plt.title("REBOUND — Stress, Recovery, and Debt (kaveri Basin)")
plt.tight_layout()
plt.show()
