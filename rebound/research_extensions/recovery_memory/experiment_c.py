"""Experiment C — compound current severity x inherited deficit.

Primary model (pre-specified):
    Y = b0 + b1*S + b2*D + b3*(S*D) + controls + basin FE

The main effect is a restricted associational estimate. The interaction is
exploratory. No outcome-derived Stage 3 feature is used as a predictor.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .stats import ols_cluster

CONTROLS = [
    "stress_duration_months",
    "gap_months",
    "pre12_obs",
    "pre_ndvi_aligned",
    "pre_lst_aligned",
    "pre_sm_aligned",
]


def analysis_frame(events: pd.DataFrame) -> pd.DataFrame:
    d = events[events["eligible"] == 1].copy()
    d["D_x_S"] = d["D"] * d["S_z"]
    d["month_c"] = d["month_start"].astype("category")
    for month in range(2, 13):
        d[f"month_{month}"] = (d["month_start"] == month).astype(float)
    return d


def _cols(basin: str, include_basin_fe: bool) -> list[str]:
    cols = ["S_z", "D", "D_x_S", *CONTROLS]
    cols += [f"month_{m}" for m in range(2, 13)]
    if include_basin_fe:
        cols += [f"basin_{b}" for b in config.BASINS[1:]]
    return cols


def support_table(events: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        d = events if basin == "POOLED" else events[events["basin"] == basin]
        d = d[d["eligible"] == 1]
        if d.empty:
            continue
        a = d.loc[d["D"] == 1, "max_csi_stress"].dropna()
        b = d.loc[d["D"] == 0, "max_csi_stress"].dropna()
        lo, hi = min(a.min(), b.min()), max(a.max(), b.max())
        if hi > lo:
            edges = np.linspace(lo, hi, 21)
            ha = np.histogram(a, bins=edges)[0] / len(a)
            hb = np.histogram(b, bins=edges)[0] / len(b)
            overlap = float(np.minimum(ha, hb).sum())
        else:
            overlap = np.nan
        d = d.copy()
        d["S_quintile"] = pd.qcut(d["S_z"], 5, labels=False, duplicates="drop")
        both = int((d.groupby("S_quintile")["D"].nunique() == 2).sum())
        rows.append(
            {
                "basin": basin,
                "n": len(d),
                "n_D1": int((d["D"] == 1).sum()),
                "n_D0": int((d["D"] == 0).sum()),
                "S_mean_D1": float(a.mean()),
                "S_sd_D1": float(a.std(ddof=1)),
                "S_mean_D0": float(b.mean()),
                "S_sd_D0": float(b.std(ddof=1)),
                "S_overlap_coefficient": overlap,
                "S_quintiles_with_both_levels": both,
                "S_min": float(d["max_csi_stress"].min()),
                "S_max": float(d["max_csi_stress"].max()),
                "complete_case_S_D_outcome": int(
                    d[["max_csi_stress", "D", "recovery_achieved_ndvi"]]
                    .notna()
                    .all(axis=1)
                    .sum()
                ),
                "complete_case_full_model": int(
                    d[["S_z", "D", "recovery_achieved_ndvi", *CONTROLS]]
                    .notna()
                    .all(axis=1)
                    .sum()
                ),
            }
        )
    return pd.DataFrame(rows)


def run_models(events: pd.DataFrame) -> pd.DataFrame:
    d = analysis_frame(events).copy()
    # Basin dummies for the pooled model.
    for basin in config.BASINS[1:]:
        d[f"basin_{basin}"] = (d["basin"] == basin).astype(float)
    rows = []
    outcomes = [
        ("recovery_achieved_ndvi", "binary_completion", "linear_probability"),
        ("recovery_achieved_lst", "binary_completion", "linear_probability"),
        ("recovery_achieved_sm", "binary_completion", "linear_probability"),
        ("max_srri", "continuous_recovery_debt", "ols"),
    ]
    for basin in list(config.BASINS) + ["POOLED"]:
        sub = d if basin == "POOLED" else d[d["basin"] == basin]
        sub = sub.dropna(subset=CONTROLS + ["S_z", "D"]).copy()
        if len(sub) < 50:
            continue
        cols = _cols(basin, include_basin_fe=(basin == "POOLED"))
        for outcome, kind, estimator in outcomes:
            frame = sub.dropna(subset=[outcome])
            if len(frame) < 50:
                continue
            fit = ols_cluster(frame, outcome, cols, group="grid_key")
            for term in ["S_z", "D", "D_x_S"]:
                est = fit.get(term)
                rows.append(
                    {
                        "basin": basin,
                        "outcome": outcome,
                        "outcome_type": kind,
                        "estimator": estimator,
                        "term": term,
                        "role": "main_effect" if term in ("D", "S_z") else "exploratory_interaction",
                        "estimate": est["estimate"],
                        "std_error": est["std_error"],
                        "ci_low": est["ci_low"],
                        "ci_high": est["ci_high"],
                        "n": fit.n,
                        "n_clusters": fit.n_groups,
                        "r2": fit.extra["r2"],
                        "note": "cluster-robust by grid; controls measured before the current event",
                    }
                )
    return pd.DataFrame(rows)


def spline_sensitivity(events: pd.DataFrame) -> pd.DataFrame:
    """Additive nonlinearity check for S (3-knot cubic spline), pooled only."""
    from sklearn.preprocessing import SplineTransformer

    d = analysis_frame(events).copy()
    for basin in config.BASINS[1:]:
        d[f"basin_{basin}"] = (d["basin"] == basin).astype(float)
    d = d.dropna(subset=CONTROLS + ["S_z", "D", "recovery_achieved_ndvi"]).copy()
    if len(d) < 100:
        return pd.DataFrame()
    spline = SplineTransformer(n_knots=4, degree=3, include_bias=False)
    basis = spline.fit_transform(d[["S_z"]])
    names = [f"S_spline_{i}" for i in range(basis.shape[1])]
    for i, name in enumerate(names):
        d[name] = basis[:, i]
    cols = names + ["D"] + [f"month_{m}" for m in range(2, 13)] + [f"basin_{b}" for b in config.BASINS[1:]]
    fit = ols_cluster(d, "recovery_achieved_ndvi", cols, group="grid_key")
    rows = []
    for term in ["D"] + names:
        est = fit.get(term)
        rows.append(
            {
                "model": "spline_S_additive",
                "term": term,
                "estimate": est["estimate"],
                "std_error": est["std_error"],
                "ci_low": est["ci_low"],
                "ci_high": est["ci_high"],
                "n": fit.n,
                "r2": fit.extra["r2"],
                "note": "sensitivity; spline terms are not individually interpreted",
            }
        )
    return pd.DataFrame(rows)


def compound_surface(events: pd.DataFrame, n_points: int = 41) -> pd.DataFrame:
    """Predicted NDVI completion over S x D, with an observed-support mask.

    Predictions use the pooled model with continuous controls at their medians
    and basin effects averaged over the six basins. Only S values inside the
    observed range are reported.
    """
    d = analysis_frame(events).copy()
    for basin in config.BASINS[1:]:
        d[f"basin_{basin}"] = (d["basin"] == basin).astype(float)
    d = d.dropna(subset=CONTROLS + ["S_z", "D", "recovery_achieved_ndvi"]).copy()
    if len(d) < 100:
        return pd.DataFrame()
    cols = _cols("POOLED", include_basin_fe=True)
    fit = ols_cluster(d, "recovery_achieved_ndvi", cols, group="grid_key")
    lo, hi = d["S_z"].quantile(0.01), d["S_z"].quantile(0.99)
    grid = np.linspace(lo, hi, n_points)
    base = {c: float(d[c].median()) for c in CONTROLS}
    for m in range(2, 13):
        base[f"month_{m}"] = float((d["month_start"] == m).mean())
    # Average basin effects over the observed basin distribution.
    basin_share = d["basin"].value_counts(normalize=True).to_dict()
    rows = []
    for s in grid:
        for dval in (0.0, 1.0):
            row = {"S_z": s, "D": dval}
            for c in CONTROLS:
                row[c] = base[c]
            for m in range(2, 13):
                row[f"month_{m}"] = base[f"month_{m}"]
            preds = []
            for basin in config.BASINS:
                frame = pd.DataFrame([row])
                frame["S_z"] = s
                frame["D"] = dval
                frame["D_x_S"] = dval * s
                for b in config.BASINS[1:]:
                    frame[f"basin_{b}"] = 1.0 if basin == b else 0.0
                X = np.column_stack([np.ones(1), frame[cols].to_numpy(float)])
                preds.append(float(X @ fit.params) * basin_share.get(basin, 0.0))
            row["predicted_ndvi_completion"] = float(np.sum(preds))
            row["n_obs_D"] = int(
                ((d["D"] == dval) & (d["S_z"].between(s - 0.05, s + 0.05))).sum()
            )
            rows.append(row)
    out = pd.DataFrame(rows)
    out["supported"] = out.groupby("D")["n_obs_D"].transform(lambda s: s >= 20)
    return out
