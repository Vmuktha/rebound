"""Leakage-guarded, basin-held-out classification helpers."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

from rebound.corrected.lineage import assert_no_target_leakage


def leave_one_basin_out(frame: pd.DataFrame, test_basin: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    if "basin" not in frame.columns:
        raise ValueError("Basin-held-out validation requires a 'basin' column")
    train = frame.loc[frame["basin"] != test_basin].copy()
    test = frame.loc[frame["basin"] == test_basin].copy()
    if train.empty or test.empty:
        raise ValueError("Both train and held-out basin partitions must be non-empty")
    if set(train.index) & set(test.index):
        raise ValueError("Train and test partitions overlap")
    return train, test


def evaluate_basin_holdout(
    frame: pd.DataFrame,
    *,
    test_basin: str,
    features: Sequence[str],
    target: str,
    lineage: Mapping[str, Sequence[str]],
    seed: int,
    n_estimators: int,
    max_depth: int | None,
) -> dict[str, float | int | str]:
    """Fit only after lineage and held-out-label checks pass."""
    assert_no_target_leakage(features, target, lineage)
    train, test = leave_one_basin_out(frame, test_basin)
    if train[target].nunique() < 2:
        raise ValueError("Training target has insufficient class variation")
    if test[target].nunique() < 2:
        raise ValueError("Held-out target has insufficient class variation for ROC-AUC")
    model = RandomForestClassifier(
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=seed,
        class_weight="balanced",
    )
    model.fit(train[list(features)], train[target])
    probability = model.predict_proba(test[list(features)])[:, 1]
    return {
        "test_basin": test_basin,
        "auc": float(roc_auc_score(test[target], probability)),
        "train_rows": int(len(train)),
        "test_rows": int(len(test)),
    }
