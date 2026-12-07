import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score, precision_score, recall_score
from sklearn.inspection import permutation_importance

# ==========================================
# LOAD DATA
# ==========================================

df = pd.read_csv("all_basins_normalized_features.csv")

BASINS = df["basin"].unique()

FEATURES = [
    "rdi_ndvi_pct",
    "rdi_lst_pct",
    "rdi_sm_pct",
    "failure_frequency_pct",
    "stress_frequency_pct"
]

print("\nCROSS-BASIN ML VALIDATION")
print("="*60)

results = []

for test_basin in BASINS:

    print(f"\nTesting on basin: {test_basin}")
    print("-"*60)

    train_df = df[df["basin"] != test_basin]
    test_df  = df[df["basin"] == test_basin]

    X_train = train_df[FEATURES]
    y_train = train_df["extreme_fragility"]

    X_test = test_df[FEATURES]
    y_test = test_df["extreme_fragility"]

    model = RandomForestClassifier(
        n_estimators=400,
        max_depth=10,
        random_state=42,
        class_weight="balanced"
    )

    model.fit(X_train, y_train)

    y_prob = model.predict_proba(X_test)[:,1]
    y_pred = (y_prob >= 0.5).astype(int)

    auc = roc_auc_score(y_test, y_prob)
    precision = precision_score(y_test, y_pred)
    recall = recall_score(y_test, y_pred)

    print(f"ROC-AUC: {auc:.4f}")
    print(f"Precision: {precision:.4f}")
    print(f"Recall: {recall:.4f}")

    # Permutation importance
    perm = permutation_importance(
        model, X_test, y_test,
        n_repeats=10,
        random_state=42,
        scoring="roc_auc"
    )

    importance_df = pd.DataFrame({
        "feature": FEATURES,
        "importance": perm.importances_mean
    }).sort_values(by="importance", ascending=False)

    print("\nTop Feature Importances:")
    print(importance_df)

    results.append({
        "test_basin": test_basin,
        "auc": auc,
        "precision": precision,
        "recall": recall
    })

# ==========================================
# SUMMARY
# ==========================================

summary = pd.DataFrame(results)

print("\n\nOVERALL PERFORMANCE SUMMARY")
print("="*60)
print(summary)

print("\nMean ROC-AUC:", summary["auc"].mean())

summary.to_csv(
    "analysis/ml/cross_basin_ml_summary.csv",
    index=False
)