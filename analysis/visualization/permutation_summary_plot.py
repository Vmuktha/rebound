import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.utils import shuffle

print("\nPERMUTATION SUMMARY PLOT")
print("="*70)

df = pd.read_csv("all_basins_normalized_features.csv")

FEATURES = [
    "rdi_ndvi_pct",
    "rdi_lst_pct",
    "rdi_sm_pct",
    "failure_frequency_pct",
    "stress_frequency_pct",
    "true_recovery_duration_pct"
]

TARGET = "extreme_fragility"
BASINS = df["basin"].unique()

feature_drops = {f: [] for f in FEATURES}

for test_basin in BASINS:

    train = df[df["basin"] != test_basin]
    test = df[df["basin"] == test_basin]

    X_train = train[FEATURES]
    y_train = train[TARGET]

    X_test = test[FEATURES]
    y_test = test[TARGET]

    model = RandomForestClassifier(
        n_estimators=300,
        max_depth=8,
        random_state=42,
        class_weight="balanced"
    )

    model.fit(X_train, y_train)

    base_auc = roc_auc_score(
        y_test,
        model.predict_proba(X_test)[:, 1]
    )

    for feature in FEATURES:

        X_perm = X_test.copy()
        X_perm[feature] = shuffle(
            X_perm[feature],
            random_state=42
        ).values

        perm_auc = roc_auc_score(
            y_test,
            model.predict_proba(X_perm)[:, 1]
        )

        drop = base_auc - perm_auc
        feature_drops[feature].append(drop)

# Compute mean drop
mean_drops = {
    f: np.mean(feature_drops[f])
    for f in FEATURES
}

# Plot
plt.figure(figsize=(8,5))
plt.bar(mean_drops.keys(), mean_drops.values())
plt.xticks(rotation=45)
plt.ylabel("Mean ROC-AUC Drop")
plt.title("Cross-Basin Structural Feature Importance")
plt.tight_layout()
plt.savefig("permutation_importance_summary.png")
plt.close()

print("Permutation summary plot saved.")