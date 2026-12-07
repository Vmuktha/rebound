"""Seeded perturbation stability with equivalent original and perturbed labels."""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd


def perturbation_stability(
    frame: pd.DataFrame,
    *,
    feature_columns: Sequence[str],
    label_function: Callable[[pd.DataFrame], Sequence[int]],
    seed: int,
    repeats: int,
    noise_std: float,
    bounds: tuple[float, float] = (0.0, 1.0),
) -> dict[str, float | int]:
    """Measure label stability using the same declared function before and after noise."""
    if repeats < 1 or noise_std < 0:
        raise ValueError("repeats must be positive and noise_std non-negative")
    missing = [column for column in feature_columns if column not in frame.columns]
    if missing:
        raise ValueError(f"Missing perturbation features: {', '.join(missing)}")
    original = np.asarray(label_function(frame.copy()))
    if original.shape != (len(frame),):
        raise ValueError("label_function must return one label per input row")
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(repeats):
        perturbed = frame.copy()
        noise = rng.normal(0.0, noise_std, size=(len(frame), len(feature_columns)))
        perturbed[list(feature_columns)] = np.clip(
            perturbed[list(feature_columns)].to_numpy(dtype=float) + noise,
            bounds[0],
            bounds[1],
        )
        changed = np.asarray(label_function(perturbed))
        scores.append(float(1.0 - np.mean(changed != original)))
    values = np.asarray(scores)
    return {
        "seed": seed,
        "repeats": repeats,
        "sss_mean": float(values.mean()),
        "sss_ci_lower": float(np.quantile(values, 0.025)),
        "sss_ci_upper": float(np.quantile(values, 0.975)),
    }
