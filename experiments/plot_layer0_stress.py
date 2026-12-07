import pandas as pd
import matplotlib.pyplot as plt

df = pd.read_csv("data/processed/kaveri/grid_stress.csv")
df["date"] = pd.to_datetime(df["date"])

# Aggregate to basin (mean stress fraction per month)
basin_ts = (
    df.groupby("date")["stress"]
    .mean()
    .reset_index()
)

plt.figure(figsize=(12,4))
plt.plot(basin_ts["date"], basin_ts["stress"], color="red")
plt.title("Layer 0 Stress Fraction — kaveri Basin")
plt.ylabel("Fraction of grid under stress")
plt.xlabel("Year")
plt.show()
