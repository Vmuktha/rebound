import pandas as pd

df = pd.read_csv("all_basins_normalized_features.csv")

print("\n===================================")
print("SYSTEMIC RISK SUMMARY")
print("===================================")

print(df["srri"].describe())

print("\nExtreme Fragility Rate:")
print(df["extreme_fragility"].mean())