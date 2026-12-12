"""Experiment A — inherited deficit and subsequent drought response.

Primary estimand: the matched difference between events preceded by an
unresolved history (D=1) and events preceded by a recovered history (D=0).
Binary outcomes use risk differences; continuous debt uses mean differences;
time-to-recovery uses discrete-time survival with administrative censoring at
six months. Uncertainty resamples exposed-grid clusters, so repeated events in
the same grid are not treated as independent.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .stats import auc, logit_cluster, smd

OUTCOMES_BINARY = [
    "recovery_achieved_ndvi",
    "recovery_achieved_lst",
    "recovery_achieved_sm",
    "persistent_degradation_ndvi",
    "persistent_degradation_lst",
    "persistent_degradation_sm",
]
OUTCOMES_CONTINUOUS = ["max_srri", "mean_srri"]
TIME_COLUMNS = ["rec_time_ndvi", "rec_time_lst", "rec_time_sm"]


def _cluster_bootstrap_mean(
    values: np.ndarray,
    clusters: np.ndarray,
    n_boot: int,
    seed: int,
) -> tuple[float, float, float, float, int]:
    uniques, codes = np.unique(clusters, return_inverse=True)
    groups = [np.where(codes == k)[0] for k in range(len(uniques))]
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_boot):
        chosen = rng.integers(0, len(groups), len(groups))
        rows = np.concatenate([groups[k] for k in chosen])
        draws.append(float(np.nanmean(values[rows])))
    draws = np.asarray(draws)
    # Two-sided percentile bootstrap p-value for a zero paired difference.
    p_value = (
        float(min(1.0, 2.0 * min(float((draws >= 0).mean()), float((draws <= 0).mean()))))
        if len(draws)
        else np.nan
    )
    return (
        float(np.nanmean(values)),
        float(np.nanquantile(draws, 0.025)),
        float(np.nanquantile(draws, 0.975)),
        p_value,
        int(np.isfinite(values).sum()),
    )


def attach_outcomes(pairs: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    index = events.set_index("event_key")
    exposed = index.loc[pairs["exposed_event_key"]]
    control = index.loc[pairs["control_event_key"]]
    out = pairs.copy()
    for col in OUTCOMES_BINARY + OUTCOMES_CONTINUOUS + TIME_COLUMNS:
        out[f"exposed_{col}"] = exposed[col].to_numpy()
        out[f"control_{col}"] = control[col].to_numpy()
    # Time-to-recovery censoring is defined only where the binary outcome is observed.
    for short in config.SHORT:
        for side in ("exposed", "control"):
            observed = out[f"{side}_recovery_achieved_{short}"]
            out[f"{side}_time_censored_{short}"] = np.where(
                observed.notna(), 1.0 - observed, np.nan
            )
    return out


def _binary_row(pair_df: pd.DataFrame, col: str, set_name: str, basin: str) -> dict | None:
    d = pair_df[[f"exposed_{col}", f"control_{col}", "exposed_grid_key"]].dropna()
    if len(d) < 2:
        return None
    values = (d[f"exposed_{col}"] - d[f"control_{col}"]).to_numpy(float)
    mean, lo, hi, p_value, n = _cluster_bootstrap_mean(
        values, d["exposed_grid_key"].to_numpy(), min(config.BOOTSTRAP, 1000), config.SEED + 11
    )
    e = float(d[f"exposed_{col}"].mean())
    c = float(d[f"control_{col}"].mean())
    return {
        "set": set_name,
        "basin": basin,
        "outcome": col,
        "outcome_type": "binary_completion" if col.startswith("recovery_achieved") else "binary_failure_mode",
        "n_pairs_complete": int(n),
        "n_exposed_grids": int(d["exposed_grid_key"].nunique()),
        "exposed_mean": e,
        "control_mean": c,
        "effect": mean,
        "ci_low": lo,
        "ci_high": hi,
        "p_value": p_value,
        "effect_scale": "risk difference (exposed - control)",
        "risk_ratio": e / c if c > 0 else np.nan,
        "method": "matched paired difference; exposed-grid cluster bootstrap",
    }


def _continuous_row(pair_df: pd.DataFrame, col: str, set_name: str, basin: str) -> dict | None:
    d = pair_df[[f"exposed_{col}", f"control_{col}", "exposed_grid_key"]].dropna()
    if len(d) < 2:
        return None
    values = (d[f"exposed_{col}"] - d[f"control_{col}"]).to_numpy(float)
    mean, lo, hi, p_value, n = _cluster_bootstrap_mean(
        values, d["exposed_grid_key"].to_numpy(), min(config.BOOTSTRAP, 1000), config.SEED + 12
    )
    return {
        "set": set_name,
        "basin": basin,
        "outcome": col,
        "outcome_type": "continuous_recovery_debt",
        "n_pairs_complete": int(n),
        "n_exposed_grids": int(d["exposed_grid_key"].nunique()),
        "exposed_mean": float(d[f"exposed_{col}"].mean()),
        "control_mean": float(d[f"control_{col}"].mean()),
        "effect": mean,
        "ci_low": lo,
        "ci_high": hi,
        "p_value": p_value,
        "effect_scale": "mean paired difference (exposed - control)",
        "risk_ratio": np.nan,
        "method": "matched paired difference; exposed-grid cluster bootstrap",
    }


def _time_row(pair_df: pd.DataFrame, short: str, set_name: str, basin: str) -> dict | None:
    col = f"rec_time_{short}"
    req = [
        f"exposed_{col}",
        f"control_{col}",
        f"exposed_recovery_achieved_{short}",
        f"control_recovery_achieved_{short}",
        "pair_id",
        "exposed_grid_key",
    ]
    d = pair_df[req]
    exp_rec = f"exposed_recovery_achieved_{short}"
    ctl_rec = f"control_recovery_achieved_{short}"
    valid = d[[exp_rec, ctl_rec]].notna().all(axis=1)
    # Recovered events must carry an observed integer recovery time; a missing
    # time is missingness, not administrative censoring.
    valid &= ~((d[exp_rec] == 1) & d[f"exposed_{col}"].isna())
    valid &= ~((d[ctl_rec] == 1) & d[f"control_{col}"].isna())
    d = d[valid]
    if len(d) < 2:
        return None
    rows = []
    for side in ("exposed", "control"):
        t = d[f"{side}_{col}"].to_numpy(float)
        recovered = d[f"{side}_recovery_achieved_{short}"].to_numpy(float)
        for i in range(len(d)):
            if recovered[i] == 1 and np.isfinite(t[i]):
                stop = int(round(t[i]))
                event = 1
            elif recovered[i] == 0:
                stop = config.TAU_R
                event = 0
            else:
                # A recovered event without an observed recovery time is missing,
                # not censored; drop that side by skipping the pair elsewhere.
                continue
            for month in range(2, stop + 1):
                rows.append(
                    {
                        "pair_id": d["pair_id"].iloc[i],
                        "month": month,
                        "event": 1 if (month == stop and event == 1) else 0,
                        "D": 1 if side == "exposed" else 0,
                    }
                )
    pp = pd.DataFrame(rows)
    if pp.empty or pp["event"].sum() == 0:
        return None
    for month in range(3, config.TAU_R + 1):
        pp[f"month_{month}"] = (pp["month"] == month).astype(float)
    terms = ["D"] + [f"month_{month}" for month in range(3, config.TAU_R + 1)]
    try:
        fit = logit_cluster(pp, "event", terms, group="pair_id")
        beta = float(fit.params[fit.names.index("D")])
        se = float(fit.se[fit.names.index("D")])
        or_est = float(np.exp(beta))
        lo = float(np.exp(beta - 1.959963984540054 * se))
        hi = float(np.exp(beta + 1.959963984540054 * se))
        converged = bool(fit.extra.get("converged", False))
    except Exception:  # pragma: no cover - degenerate matched sample
        or_est, lo, hi, converged = np.nan, np.nan, np.nan, False
    return {
        "set": set_name,
        "basin": basin,
        "outcome": col,
        "outcome_type": "time_to_recovery",
        "n_pairs_complete": int(len(d)),
        "n_exposed_grids": int(d["exposed_grid_key"].nunique()),
        "exposed_mean": float(d[f"exposed_{col}"].mean()),
        "control_mean": float(d[f"control_{col}"].mean()),
        "effect": or_est,
        "ci_low": lo,
        "ci_high": hi,
        "effect_scale": "discrete-time hazard odds ratio (D=1 vs D=0); non-recovery censored at 6 months",
        "risk_ratio": np.nan,
        "method": "discrete-time logit, months 2-6, month dummies; cluster-robust by matched pair",
        "n_censored_exposed": int((d[f"exposed_recovery_achieved_{short}"] == 0).sum()),
        "n_censored_control": int((d[f"control_recovery_achieved_{short}"] == 0).sum()),
        "model_converged": converged,
    }


def _km_curve(pair_df: pd.DataFrame, short: str) -> pd.DataFrame:
    out = []
    req = [
        f"exposed_rec_time_{short}",
        f"control_rec_time_{short}",
        f"exposed_recovery_achieved_{short}",
        f"control_recovery_achieved_{short}",
    ]
    d = pair_df[req]
    exp_rec = f"exposed_recovery_achieved_{short}"
    ctl_rec = f"control_recovery_achieved_{short}"
    valid = d[[exp_rec, ctl_rec]].notna().all(axis=1)
    valid &= ~((d[exp_rec] == 1) & d[f"exposed_rec_time_{short}"].isna())
    valid &= ~((d[ctl_rec] == 1) & d[f"control_rec_time_{short}"].isna())
    d = d[valid]
    for side in ("exposed", "control"):
        t = d[f"{side}_rec_time_{short}"].to_numpy(float)
        recovered = d[f"{side}_recovery_achieved_{short}"].to_numpy(float)
        stop = np.where(recovered == 1, np.rint(t), config.TAU_R).astype(int)
        at_risk = len(stop)
        surv = 1.0
        for month in range(2, config.TAU_R + 1):
            events = int(np.sum((stop == month) & (recovered == 1)))
            censored = int(np.sum((stop == month) & (recovered == 0)))
            if at_risk > 0:
                surv *= 1 - events / at_risk
            out.append(
                {
                    "month": month,
                    "group": side,
                    "at_risk": at_risk,
                    "events": events,
                    "censored": censored,
                    "cumulative_recovery": 1 - surv,
                }
            )
            at_risk -= events + censored
    return pd.DataFrame(out)


def exposure_definition_sensitivity(events: pd.DataFrame) -> pd.DataFrame:
    """Descriptive crude contrasts for the pre-specified alternative exposures.

    These are feasibility checks, not inferential effects. They reproduce the
    authoritative exposure-definition table and must not be substituted for the
    primary exposure.
    """
    d = events[events["eligible"] == 1].copy()
    median_srri = d["prev_max_srri"].median()
    definitions = {
        "prior_ndvi_nonrecovery": (d["D"] == 1, d["D"].notna()),
        "prior_all3_nonrecovery": (
            d["prev_all3_recovered"] == 0,
            d["prev_all3_recovered"].notna(),
        ),
        "prior_none_recovered": (
            (d["prev_recovery_achieved_ndvi"] == 0)
            & (d["prev_recovery_achieved_lst"] == 0)
            & (d["prev_recovery_achieved_sm"] == 0),
            d["prev_recovery_achieved_ndvi"].notna()
            & d["prev_recovery_achieved_lst"].notna()
            & d["prev_recovery_achieved_sm"].notna(),
        ),
        "prior_ndvi_persistent_degradation": (
            d["prev_persistent_degradation_ndvi"] == 1,
            d["prev_persistent_degradation_ndvi"].notna(),
        ),
        "prior_ndvi_slow_recovery_ge4m": (
            d["prev_rec_time_ndvi"] >= 4,
            d["prev_rec_time_ndvi"].notna(),
        ),
        "prior_max_srri_above_median": (
            d["prev_max_srri"] > median_srri,
            d["prev_max_srri"].notna(),
        ),
    }
    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        base = d if basin == "POOLED" else d[d["basin"] == basin]
        for name, (mask, valid) in definitions.items():
            g = base[valid.loc[base.index]]
            m = mask.loc[g.index]
            g1 = g[m]
            g0 = g[~m]
            y1 = 1.0 - float(g1["recovery_achieved_ndvi"].mean())
            y0 = 1.0 - float(g0["recovery_achieved_ndvi"].mean())
            rows.append(
                {
                    "basin": basin,
                    "exposure_definition": name,
                    "n_valid": int(len(g)),
                    "n_D1": int(len(g1)),
                    "n_D0": int(len(g0)),
                    "prevalence": float(len(g1) / len(g)) if len(g) else np.nan,
                    "ndvi_non_recovery_D1": y1,
                    "ndvi_non_recovery_D0": y0,
                    "ndvi_risk_difference": y1 - y0,
                    "role": "descriptive sensitivity only; not the primary exposure",
                }
            )
    return pd.DataFrame(rows)


def run(events: pd.DataFrame, pairs_by_set: dict[str, pd.DataFrame], n_boot: int = 1000) -> dict[str, pd.DataFrame]:
    effects = []
    km = []
    for set_name, pairs in pairs_by_set.items():
        if pairs.empty:
            continue
        pair_df = attach_outcomes(pairs, events)
        km.append(_km_curve(pair_df, "ndvi").assign(set=set_name, basin="POOLED"))
        for basin in list(config.BASINS) + ["POOLED"]:
            sub = pair_df if basin == "POOLED" else pair_df[pair_df["basin"] == basin]
            if sub.empty:
                continue
            for col in OUTCOMES_BINARY:
                row = _binary_row(sub, col, set_name, basin)
                if row:
                    effects.append(row)
            for col in OUTCOMES_CONTINUOUS:
                row = _continuous_row(sub, col, set_name, basin)
                if row:
                    effects.append(row)
            for short in config.SHORT:
                row = _time_row(sub, short, set_name, basin)
                if row:
                    effects.append(row)
    return {"effects": pd.DataFrame(effects), "km": pd.concat(km, ignore_index=True) if km else pd.DataFrame()}


def matching_diagnostics(
    eligible: pd.DataFrame,
    within_pairs: pd.DataFrame,
    between_pairs: pd.DataFrame,
    within_diag: pd.DataFrame,
    between_diag: pd.DataFrame,
) -> pd.DataFrame:
    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        base = eligible if basin == "POOLED" else eligible[eligible["basin"] == basin]
        wp = within_pairs if basin == "POOLED" else within_pairs[within_pairs["basin"] == basin]
        bp = between_pairs if basin == "POOLED" else between_pairs[between_pairs["basin"] == basin]
        wd = within_diag if basin == "POOLED" else within_diag[within_diag["basin"] == basin]
        bd = between_diag if basin == "POOLED" else between_diag[between_diag["basin"] == basin]
        both_level = base.groupby("grid_key")["D"].agg(["min", "max"])
        # Count D1 events with at least one same-grid D0 inside the caliper.
        cand = 0
        feasibility_approx = 0
        for _, block in base[base["D"].notna()].groupby("grid_key"):
            a = block.loc[block["D"] == 1, "S_z"].to_numpy()
            b = block.loc[block["D"] == 0, "S_z"].to_numpy()
            if len(a) and len(b):
                dist = np.abs(a[:, None] - b[None, :])
                cand += int((dist <= config.CALIPER_SD + 1e-12).any(axis=1).sum())
                # The feasibility diagnostic counted every D1 event in a grid
                # when the first D1 event had a caliper candidate. Reproduce
                # that grid-level upper bound for reconciliation only.
                first = block.loc[block["D"] == 1].sort_values(["event_id"])
                z0 = float(first["S_z"].iloc[0])
                if (np.abs(b - z0) <= config.CALIPER_SD + 1e-12).any():
                    feasibility_approx += len(a)
        rows.append(
            {
                "basin": basin,
                "eligible_events": len(base),
                "D1_events": int((base["D"] == 1).sum()),
                "D0_events": int((base["D"] == 0).sum()),
                "unique_grids_eligible": int(base["grid_key"].nunique()),
                "grids_with_both_levels": int(((both_level["min"] == 0) & (both_level["max"] == 1)).sum()),
                "within_pairs": len(wp),
                "within_unique_exposed_events": int(wp["exposed_event_key"].nunique()) if len(wp) else 0,
                "within_unique_exposed_grids": int(wp["exposed_grid_key"].nunique()) if len(wp) else 0,
                "within_D1_with_candidate": cand,
                "within_D1_feasibility_grid_upper_bound": feasibility_approx,
                "between_pairs": len(bp),
                "between_unique_exposed_events": int(bp["exposed_event_key"].nunique()) if len(bp) else 0,
                "between_unique_exposed_grids": int(bp["exposed_grid_key"].nunique()) if len(bp) else 0,
                "between_unmatched_D1": int(len(bd)),
                "between_unmatched_no_stratum": int((bd["reason"] == "no_control_in_exact_stratum").sum()) if len(bd) else 0,
                "between_unmatched_caliper_exhausted": int((bd["reason"] == "no_available_control_within_caliper").sum()) if len(bd) else 0,
                "between_matched_pct_D1": float(len(bp) / max(int((base["D"] == 1).sum()), 1)),
                "between_caliper_SD": config.CALIPER_SD,
                "within_caliper_SD": config.CALIPER_SD,
            }
        )
    return pd.DataFrame(rows)
