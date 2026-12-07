import pandas as pd

df = pd.read_csv("afri_per_basin.csv")

print("\n====================================")
print("AFRI vs SRRI Correlation")
print("====================================")

for basin in df["basin"].unique():

    print(f"\nBASIN: {basin}")
    print("------------------------------------")

    sub = df[df["basin"] == basin]

    corr = sub["afri"].corr(sub["srri_pct"])

    print("Correlation (AFRI vs SRRI_pct):", round(corr, 4))