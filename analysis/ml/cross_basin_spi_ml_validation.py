import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    roc_auc_score,
    precision_recall_curve,
    auc,
    precision_score,
    recall_score
)

print("\nCROSS-BASIN SPI SEVERE – OPTIMIZED THRESHOLD")
print("="*80)

df = pd.read_csv("analysis/ml/spi_ml_dataset.csv")

BASINS = df["basin"].unique()

FEATURES = [
    "rdi_ndvi",
    "rdi_lst",
    "rdi_sm",
    "srri",
    "stress_state"
]

results = []

for test_basin in BASINS:

    print(f"\nTesting on basin: {test_basin}")
    print("-"*60)

    train_df = df[df["basin"] != test_basin]
    test_df  = df[df["basin"] == test_basin]

    X_train = train_df[FEATURES]
    y_train = train_df["spi_severe"]

    X_test = test_df[FEATURES]
    y_test = test_df["spi_severe"]

    model = RandomForestClassifier(
        n_estimators=400,
        max_depth=8,
        class_weight="balanced",
        random_state=42
    )

    model.fit(X_train, y_train)

    # ---- TRAIN PROBABILITIES (for threshold selection)
    train_probs = model.predict_proba(X_train)[:,1]

    precision_train, recall_train, thresholds_train = precision_recall_curve(
        y_train, train_probs
    )

    f1_scores = (2 * precision_train * recall_train) / (
        precision_train + recall_train + 1e-8
    )

    best_index = np.argmax(f1_scores)
    best_threshold = thresholds_train[best_index]

    # ---- TEST PROBABILITIES
    test_probs = model.predict_proba(X_test)[:,1]

    roc = roc_auc_score(y_test, test_probs)

    precision_test, recall_test, _ = precision_recall_curve(y_test, test_probs)
    pr_auc = auc(recall_test, precision_test)

    y_pred_opt = (test_probs >= best_threshold).astype(int)

    precision_opt = precision_score(y_test, y_pred_opt)
    recall_opt = recall_score(y_test, y_pred_opt)

    print(f"ROC-AUC: {roc:.3f}")
    print(f"PR-AUC: {pr_auc:.3f}")
    print(f"Optimal Threshold (from training): {best_threshold:.3f}")
    print(f"Optimized Precision: {precision_opt:.3f}")
    print(f"Optimized Recall: {recall_opt:.3f}")

    results.append({
        "basin": test_basin,
        "roc_auc": roc,
        "pr_auc": pr_auc,
        "precision_opt": precision_opt,
        "recall_opt": recall_opt
    })

summary = pd.DataFrame(results)

print("\nFINAL CROSS-BASIN SUMMARY")
print("="*80)
print(summary)
print("\nMean ROC-AUC:", summary["roc_auc"].mean())
print("Mean PR-AUC:", summary["pr_auc"].mean())