import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.utils import shuffle

print("\nPERMUTATION IMPORTANCE – CROSS BASIN")
print("="*75)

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

for test_basin in BASINS:

    print(f"\nTesting Basin: {test_basin}")
    print("-"*60)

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

    base_probs = model.predict_proba(X_test)[:, 1]
    base_auc = roc_auc_score(y_test, base_probs)

    print(f"Base ROC-AUC: {base_auc:.4f}")

    print("\nFeature Importance via Permutation:")

    for feature in FEATURES:

        X_test_permuted = X_test.copy()

        X_test_permuted[feature] = shuffle(
            X_test_permuted[feature],
            random_state=42
        ).values

        perm_probs = model.predict_proba(X_test_permuted)[:, 1]
        perm_auc = roc_auc_score(y_test, perm_probs)

        drop = base_auc - perm_auc

        print(f"{feature} → AUC drop: {drop:.4f}")