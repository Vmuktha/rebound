import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score, precision_recall_curve, auc
from sklearn.metrics import precision_score, recall_score
from sklearn.model_selection import train_test_split

print("\nSPI ML – THRESHOLD OPTIMIZATION")
print("="*70)

df = pd.read_csv("analysis/ml/spi_ml_dataset.csv")

BASINS = df["basin"].unique()

results = []

for BASIN in BASINS:

    print(f"\nTesting Basin: {BASIN}")
    print("-"*60)

    basin_df = df[df["basin"] == BASIN].copy()

    X = basin_df[[
        "rdi_ndvi",
        "rdi_lst",
        "rdi_sm",
        "srri",
        "stress_state"
    ]]

    y = basin_df["spi_severe"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=42
    )

    model = RandomForestClassifier(
        n_estimators=300,
        max_depth=6,
        class_weight="balanced",
        random_state=42
    )

    model.fit(X_train, y_train)

    probs = model.predict_proba(X_test)[:,1]

    roc = roc_auc_score(y_test, probs)

    precision, recall, thresholds = precision_recall_curve(y_test, probs)
    pr_auc = auc(recall, precision)

    # Find best threshold by F1
    f1_scores = (2 * precision * recall) / (precision + recall + 1e-8)
    best_index = np.argmax(f1_scores)
    best_threshold = thresholds[best_index]

    y_pred_opt = (probs >= best_threshold).astype(int)

    precision_opt = precision_score(y_test, y_pred_opt)
    recall_opt = recall_score(y_test, y_pred_opt)

    print(f"ROC-AUC: {roc:.3f}")
    print(f"PR-AUC: {pr_auc:.3f}")
    print(f"Best Threshold: {best_threshold:.3f}")
    print(f"Optimized Precision: {precision_opt:.3f}")
    print(f"Optimized Recall: {recall_opt:.3f}")

    results.append({
        "basin": BASIN,
        "roc_auc": roc,
        "pr_auc": pr_auc,
        "precision_opt": precision_opt,
        "recall_opt": recall_opt
    })

summary = pd.DataFrame(results)

print("\nOVERALL SUMMARY")
print("="*70)
print(summary)
print("\nMean ROC-AUC:", summary["roc_auc"].mean())
print("Mean PR-AUC:", summary["pr_auc"].mean())