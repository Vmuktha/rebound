"""Experiment B3 — exploratory phase-space trajectories.

Only descriptive trajectory geometry is computed, and only for the all-three
recovery-time set. Standardization is per event and uses the observed pre-event
months; the percentile-normalised sensitivity uses a basin-level reference
distribution built from observed pre-event months. Loop area is reported only
for gap-free observed trajectories.

No tipping-point, irreversibility, regime-shift or alternative-stable-state
claim is made.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def _standardise(values: np.ndarray, pre_mask: np.ndarray) -> tuple[np.ndarray, float, float]:
    pre = values[pre_mask]
    if len(pre) < 4:
        return np.full_like(values, np.nan, dtype=float), np.nan, np.nan
    mu = float(np.nanmean(pre))
    sd = float(np.nanstd(pre, ddof=1))
    if not np.isfinite(sd) or sd <= 1e-9:
        return np.full_like(values, np.nan, dtype=float), mu, sd
    return (values - mu) / sd, mu, sd


def _shoelace(x: np.ndarray, y: np.ndarray) -> float:
    return float(0.5 * np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))


def _projection_area(
    x: np.ndarray, y: np.ndarray, rel: np.ndarray, complete: bool
) -> tuple[float, float, float]:
    if not complete or len(rel) < 12:
        return np.nan, np.nan, np.nan
    raw = _shoelace(x, y)
    span = max(float(np.ptp(x) * np.ptp(y)), 1e-9)
    orientation = 1.0 if raw > 0 else (-1.0 if raw < 0 else 0.0)
    return raw, raw / span, orientation


def _percentile(values: np.ndarray, reference: np.ndarray) -> np.ndarray:
    ref = np.sort(reference[np.isfinite(reference)])
    if len(ref) < 20:
        return np.full_like(values, np.nan, dtype=float)
    ranks = np.searchsorted(ref, values, side="right")
    return ranks / len(ref)


def _lag_corr(a: np.ndarray, b: np.ndarray, lag: int) -> float:
    if lag == 0:
        x, y = a, b
    elif len(a) > lag:
        x, y = a[:-lag], b[lag:]
    else:
        return np.nan
    if len(x) < 4 or np.std(x) == 0 or np.std(y) == 0:
        return np.nan
    return float(np.corrcoef(x, y)[0, 1])


def build_phase_space(trajectories: pd.DataFrame, events: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    meta = events[
        (events["eligible"] == 1) & (events["all3_rec_time"] == 1)
    ][
        [
            "event_key",
            "basin",
            "grid_key",
            "D",
            "inherited_state",
            "all3_rec_time",
            "rec_time_gap",
            "max_csi_stress",
            "S_z",
        ]
    ].drop_duplicates("event_key")
    allowed = set(meta["event_key"])
    traj = trajectories[trajectories["event_key"].isin(allowed)].copy()

    # First pass: identify candidate events and build the basin-level pre-event
    # reference distributions used by the percentile-normalisation sensitivity.
    candidates: dict[str, pd.DataFrame] = {}
    reference: dict[str, dict[str, np.ndarray]] = {}
    for key, t in traj.groupby("event_key", sort=False):
        t = t.sort_values("rel_month")
        obs = t[t["observed"] == 1]
        pre = obs[obs["phase"] == "pre"]
        post = obs[obs["phase"] == "post"]
        if len(pre) < config.MIN_PRE_MONTHS or len(post) < config.MIN_POST_MONTHS:
            continue
        if len(obs) < config.MIN_PRE_MONTHS + config.MIN_POST_MONTHS:
            continue
        candidates[key] = obs
        basin = t["basin"].iloc[0]
        bucket = reference.setdefault(basin, {"ndvi": [], "lst": [], "sm": []})
        bucket["ndvi"].append(pre["ndvi"].to_numpy(float))
        bucket["lst"].append(pre["lst"].to_numpy(float))
        bucket["sm"].append(pre["soil_moisture"].to_numpy(float))
    reference = {
        basin: {k: np.concatenate(v) for k, v in vals.items()}
        for basin, vals in reference.items()
    }

    rows = []
    for key, obs in candidates.items():
        basin = obs["basin"].iloc[0]
        rel = obs["rel_month"].to_numpy(int)
        expected = np.arange(rel.min(), rel.max() + 1)
        complete = len(rel) == len(expected) and np.array_equal(rel, expected)
        pre_mask = obs["phase"].to_numpy() == "pre"
        post_mask = obs["phase"].to_numpy() == "post"

        z = {}
        ok = True
        for name, col in [("ndvi", "ndvi"), ("lst", "lst"), ("sm", "soil_moisture")]:
            values = obs[col].to_numpy(float)
            z[name], _, _ = _standardise(values, pre_mask)
            if not np.isfinite(z[name]).all():
                ok = False
        if not ok:
            continue

        # Percentile-normalised sensitivity, using basin pre-event references.
        pct = {}
        for name in ("ndvi", "lst", "sm"):
            pct[name] = _percentile(obs[
                {"ndvi": "ndvi", "lst": "lst", "sm": "soil_moisture"}[name]
            ].to_numpy(float), reference[basin][name])
            if not np.isfinite(pct[name]).all():
                ok = False
        if not ok:
            continue

        pre_centroid = np.array([np.mean(z[k][pre_mask]) for k in ("ndvi", "lst", "sm")])
        post_centroid = np.array([np.mean(z[k][post_mask]) for k in ("ndvi", "lst", "sm")])
        pre_centroid_pct = np.array([np.mean(pct[k][pre_mask]) for k in ("ndvi", "lst", "sm")])
        post_centroid_pct = np.array([np.mean(pct[k][post_mask]) for k in ("ndvi", "lst", "sm")])

        area_sm, area_sm_norm, orient_sm = _projection_area(
            z["sm"], z["ndvi"], rel, complete
        )
        area_lst, area_lst_norm, orient_lst = _projection_area(
            z["lst"], z["ndvi"], rel, complete
        )
        area_lst_sm, area_lst_sm_norm, orient_lst_sm = _projection_area(
            z["sm"], z["lst"], rel, complete
        )
        area_pct, area_pct_norm, orient_pct = _projection_area(
            pct["sm"], pct["ndvi"], rel, complete
        )

        rows.append(
            {
                "event_key": key,
                "basin": basin,
                "grid_key": obs["grid_key"].iloc[0] if "grid_key" in obs.columns else None,
                "n_observed_points": len(obs),
                "pre_months": int(pre_mask.sum()),
                "post_months": int(post_mask.sum()),
                "complete_consecutive": bool(complete),
                "trajectory_start_rel": int(rel.min()),
                "trajectory_end_rel": int(rel.max()),
                "pre_centroid_ndvi_z": float(pre_centroid[0]),
                "pre_centroid_lst_z": float(pre_centroid[1]),
                "pre_centroid_sm_z": float(pre_centroid[2]),
                "post_centroid_ndvi_z": float(post_centroid[0]),
                "post_centroid_lst_z": float(post_centroid[1]),
                "post_centroid_sm_z": float(post_centroid[2]),
                "centroid_shift_ndvi": float(post_centroid[0] - pre_centroid[0]),
                "centroid_shift_lst": float(post_centroid[1] - pre_centroid[1]),
                "centroid_shift_sm": float(post_centroid[2] - pre_centroid[2]),
                "return_distance": float(np.linalg.norm(post_centroid - pre_centroid)),
                "return_distance_ndvi_sm": float(
                    np.hypot(
                        post_centroid[0] - pre_centroid[0],
                        post_centroid[2] - pre_centroid[2],
                    )
                ),
                "return_distance_pct": float(
                    np.linalg.norm(post_centroid_pct - pre_centroid_pct)
                ),
                "loop_area_z": area_sm,
                "loop_area_normalised": area_sm_norm,
                "orientation": orient_sm,
                "loop_area_ndvi_lst": area_lst,
                "loop_area_normalised_ndvi_lst": area_lst_norm,
                "orientation_ndvi_lst": orient_lst,
                "loop_area_lst_sm": area_lst_sm,
                "loop_area_normalised_lst_sm": area_lst_sm_norm,
                "orientation_lst_sm": orient_lst_sm,
                "loop_area_pct_ndvi_sm": area_pct,
                "loop_area_pct_normalised": area_pct_norm,
                "orientation_pct": orient_pct,
                "corr_lag0": _lag_corr(z["ndvi"], z["sm"], 0),
                "corr_lag1": _lag_corr(z["ndvi"], z["sm"], 1),
                "corr_lag2": _lag_corr(z["ndvi"], z["sm"], 2),
                "corr_lag3": _lag_corr(z["ndvi"], z["sm"], 3),
                "corr_ndvi_lst": _lag_corr(z["ndvi"], z["lst"], 0),
                "corr_ndvi_sm": _lag_corr(z["ndvi"], z["sm"], 0),
                "corr_lst_sm": _lag_corr(z["lst"], z["sm"], 0),
            }
        )
    out = pd.DataFrame(rows)
    if out.empty:
        return out, out
    add_cols = ["event_key"] + [
        c for c in meta.columns if c != "event_key" and c not in out.columns
    ]
    out = out.merge(meta[add_cols], on="event_key", how="left")
    out["analysis_role"] = "exploratory"

    aggregates = []
    for basin in list(config.BASINS) + ["POOLED"]:
        d = out if basin == "POOLED" else out[out["basin"] == basin]
        if d.empty:
            continue
        complete = d[d["complete_consecutive"]]
        aggregates.append(
            {
                "basin": basin,
                "events_with_trajectory": len(d),
                "events_gap_free_loop": len(complete),
                "mean_return_distance": d["return_distance"].mean(),
                "median_return_distance": d["return_distance"].median(),
                "mean_loop_area_z": complete["loop_area_z"].mean() if len(complete) else np.nan,
                "median_loop_area_z": complete["loop_area_z"].median() if len(complete) else np.nan,
                "mean_loop_area_pct": complete["loop_area_pct_ndvi_sm"].mean() if len(complete) else np.nan,
                "median_loop_area_pct": complete["loop_area_pct_ndvi_sm"].median() if len(complete) else np.nan,
                "pct_positive_orientation": (
                    float((complete["orientation"] > 0).mean()) if len(complete) else np.nan
                ),
                "pct_positive_orientation_pct": (
                    float((complete["orientation_pct"] > 0).mean()) if len(complete) else np.nan
                ),
                "median_corr_lag0": d["corr_lag0"].median(),
                "median_corr_lag1": d["corr_lag1"].median(),
                "median_corr_lag2": d["corr_lag2"].median(),
                "median_corr_lag3": d["corr_lag3"].median(),
                "median_corr_ndvi_lst": d["corr_ndvi_lst"].median(),
                "median_corr_ndvi_sm": d["corr_ndvi_sm"].median(),
                "median_corr_lst_sm": d["corr_lst_sm"].median(),
                "role": "exploratory; not evidence of hysteresis or tipping",
            }
        )
    return out, pd.DataFrame(aggregates)
