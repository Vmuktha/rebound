import pandas as pd
from sklearn.metrics import roc_auc_score

df = pd.read_csv("afri_per_basin.csv")

print("\n====================================")
print("AFRI VALIDATION")
print("====================================")

for basin in df["basin"].unique():

    print(f"\nBASIN: {basin}")
    print("------------------------------------")

    sub = df[df["basin"] == basin]

    if sub["extreme_fragility"].nunique() < 2:
        print("Not enough class variation.")
        continue

    auc = roc_auc_score(sub["extreme_fragility"], sub["afri"])

    print("AFRI ROC-AUC:", round(auc, 4))