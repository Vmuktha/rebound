"""Analysis A — within-grid covariate adjustment and design decomposition."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config, data
from .models import conditional_logit, pair_fe_lpm


def cluster_bootstrap_mean(
    values: np.ndarray,
    groups: np.ndarray,
    n_boot: int,
    seed: int,
) -> tuple[float, float, float, float, np.ndarray, int]:
    """Percentile bootstrap of a mean, resampling grid clusters."""
    values = np.asarray(values, dtype=float)
    groups = np.asarray(groups)
    valid = np.isfinite(values)
    values = values[valid]
    groups = groups[valid]
    codes, uniques = pd.factorize(groups, sort=True)
    rows_by_group = [np.where(codes == i)[0] for i in range(len(uniques))]
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_boot):
        chosen = rng.integers(0, len(uniques), len(uniques))
        rows = np.concatenate([rows_by_group[i] for i in chosen])
        draws.append(float(values[rows].mean()))
    draws = np.asarray(draws)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = min(1.0, 2.0 * min(float((draws >= 0).mean()), float((draws <= 0).mean())))
    return float(values.mean()), float(lo), float(hi), p, draws, len(uniques)


def verify_pairs(
    within: pd.DataFrame,
    events: pd.DataFrame,
    v1_effects: pd.DataFrame,
) -> pd.DataFrame:
    """Reproduce the original 363-pair analysis from genuine event records."""
    d = within
    exposed_outcome = d["exposed_recovery_achieved_ndvi"].to_numpy(float)
    control_outcome = d["control_recovery_achieved_ndvi"].to_numpy(float)
    checks = [
        ("pair_count", 363, len(d)),
        ("unique_pair_ids", 363, int(d["pair_id"].nunique())),
        ("unique_exposed_events", 363, int(d["exposed_event_key"].nunique())),
        ("unique_control_events", 363, int(d["control_event_key"].nunique())),
        ("unique_grids", 358, int(d["exposed_grid_key"].nunique())),
        (
            "exposed_completion",
            309,
            int((d["exposed_recovery_achieved_ndvi"] == 1).sum()),
        ),
        (
            "control_completion",
            228,
            int((d["control_recovery_achieved_ndvi"] == 1).sum()),
        ),
        (
            "discordant_pairs",
            141,
            int((exposed_outcome != control_outcome).sum()),
        ),
        (
            "exposed_only_discordant",
            111,
            int(((exposed_outcome == 1) & (control_outcome == 0)).sum()),
        ),
        (
            "control_only_discordant",
            30,
            int(((exposed_outcome == 0) & (control_outcome == 1)).sum()),
        ),
    ]
    rows = [
        {
            "check": name,
            "expected": expected,
            "observed": observed,
            "match": expected == observed,
        }
        for name, expected, observed in checks
    ]
    rd = float((exposed_outcome - control_outcome).mean())
    v1_row = v1_effects[
        (v1_effects["set"] == config.WITHIN_SET)
        & (v1_effects["basin"] == "POOLED")
        & (v1_effects["outcome"] == config.OUTCOME)
    ].iloc[0]
    rows.append(
        {
            "check": "unadjusted_risk_difference",
            "expected": float(v1_row["effect"]),
            "observed": rd,
            "match": bool(abs(rd - float(v1_row["effect"])) < 1e-12),
        }
    )
    # Outcome coding agrees with the frozen event table on both sides.
    index = events.set_index("event_key")
    for side in ("exposed", "control"):
        merged = d[[f"{side}_event_key", f"{side}_recovery_achieved_ndvi"]].merge(
            index[["recovery_achieved_ndvi"]],
            left_on=f"{side}_event_key",
            right_index=True,
            how="left",
        )
        agree = bool(
            (
                merged[f"{side}_recovery_achieved_ndvi"]
                == merged["recovery_achieved_ndvi"]
            ).all()
        )
        rows.append(
            {
                "check": f"{side}_outcome_matches_event_history",
                "expected": True,
                "observed": agree,
                "match": agree,
            }
        )
    return pd.DataFrame(rows)


def balance_table(
    events: pd.DataFrame,
    pairs: pd.DataFrame,
    sets: tuple[str, ...],
) -> pd.DataFrame:
    """Crude and matched standardised mean differences, recomputed from events."""
    eligible = events[events["D"].notna()]
    rows = []
    for covariate in config.BALANCE_COVARIATES:
        a = eligible.loc[eligible["D"] == 1, covariate].dropna()
        b = eligible.loc[eligible["D"] == 0, covariate].dropna()
        pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2.0)
        before = float((a.mean() - b.mean()) / pooled) if pooled > 0 else np.nan
        row = {
            "covariate": covariate,
            "crude_smd_D1_minus_D0": before,
            "crude_mean_D1": float(a.mean()),
            "crude_mean_D0": float(b.mean()),
        }
        for set_name in sets:
            sub = pairs[pairs["set"] == set_name]
            if sub.empty:
                row[f"{set_name}_smd_after"] = np.nan
                row[f"{set_name}_n_exposed_unique"] = 0
                row[f"{set_name}_n_control_unique"] = 0
                continue
            # v1 computes balance on unique matched events, not on pair rows.
            exposed = events[
                events["event_key"].isin(set(sub["exposed_event_key"]))
            ]
            control = events[
                events["event_key"].isin(set(sub["control_event_key"]))
            ]
            x1 = exposed[covariate].dropna()
            x0 = control[covariate].dropna()
            sp = np.sqrt((x1.var(ddof=1) + x0.var(ddof=1)) / 2.0)
            row[f"{set_name}_smd_after"] = (
                float((x1.mean() - x0.mean()) / sp) if sp > 0 else np.nan
            )
            row[f"{set_name}_n_exposed_unique"] = int(len(exposed))
            row[f"{set_name}_n_control_unique"] = int(len(control))
        rows.append(row)
    return pd.DataFrame(rows)


def _set_frame(pairs: pd.DataFrame, set_name: str) -> pd.DataFrame:
    d = pairs[pairs["set"] == set_name].copy()
    if d.empty:
        raise ValueError(f"Missing frozen analysis set {set_name}")
    return d


def run_adjustment(
    pairs: pd.DataFrame,
    events: pd.DataFrame,
    set_name: str,
    n_boot: int,
    seed: int,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Fit the nested pair-FE and conditional-logit ladder for one frozen set."""
    d = _set_frame(pairs, set_name)
    if "exposed_basin" not in d.columns:
        d = data.attach_event_fields(d, events)
    all_covariates = sorted(
        {c for _, _, covs in config.MODELS for c in covs}
    )
    long = data.pair_long(d, all_covariates)
    adjustment_rows = []
    coefficient_rows = []
    conditional_rows = []
    diagnostics_rows = []
    exposed = d.drop_duplicates("exposed_event_key")
    control = d.drop_duplicates("control_event_key")
    smds = []
    for covariate in config.BALANCE_COVARIATES:
        a = exposed[f"exposed_{covariate}"].dropna()
        b = control[f"control_{covariate}"].dropna()
        sp = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2.0)
        if sp > 0:
            smds.append(abs(float((a.mean() - b.mean()) / sp)))
    max_smd = max(smds) if smds else np.nan
    for model_index, (model_name, model_label, covariates) in enumerate(config.MODELS):
        fit = pair_fe_lpm(
            long,
            covariates,
            n_boot=n_boot,
            seed=seed + 10 * model_index,
        )
        i = fit.names.index("D")
        cond = conditional_logit(
            long,
            covariates,
            n_boot=n_boot,
            seed=seed + 100 + 10 * model_index,
        )
        j = cond.names.index("D")
        exposed_mean = float(d["exposed_recovery_achieved_ndvi"].mean())
        control_mean = float(d["control_recovery_achieved_ndvi"].mean())
        adjustment_rows.append(
            {
                "analysis_set": set_name,
                "set_role": config.SET_ROLE.get(set_name, set_name),
                "estimand_population": config.SET_ESTIMAND.get(set_name, ""),
                "model": model_name,
                "model_label": model_label,
                "covariates": ";".join(covariates) if covariates else "none",
                "outcome": config.OUTCOME,
                "effect_scale": config.PRIMARY_EFFECT,
                "n_pairs": fit.n_pairs,
                "n_events": fit.n_events,
                "n_unique_exposed_grids": fit.n_clusters,
                "n_unique_control_grids": fit.n_control_clusters,
                "n_discordant_pairs": fit.n_discordant,
                "n_concordant_pairs": fit.n_pairs - fit.n_discordant,
                "exposed_completion": exposed_mean,
                "control_completion": control_mean,
                "risk_difference": float(fit.params[i]),
                "risk_difference_pp": float(fit.params[i]) * 100,
                "ci_low": fit.ci_bootstrap_low,
                "ci_high": fit.ci_bootstrap_high,
                "ci_low_pp": fit.ci_bootstrap_low * 100,
                "ci_high_pp": fit.ci_bootstrap_high * 100,
                "p_value": fit.p_bootstrap,
                "bootstrap_mean": fit.bootstrap_mean,
                "bootstrap_draws": int(len(fit.bootstrap_draws)),
                "analytic_oneway_se": float(fit.se_oneway[i]),
                "analytic_oneway_ci_low": float(fit.ci_oneway_low[i]),
                "analytic_oneway_ci_high": float(fit.ci_oneway_high[i]),
                "analytic_twoway_se": float(fit.se_twoway[i]),
                "analytic_twoway_ci_low": float(fit.ci_twoway_low[i]),
                "analytic_twoway_ci_high": float(fit.ci_twoway_high[i]),
                "conditional_logit_or": float(np.exp(cond.params[j])),
                "conditional_logit_ci_low": float(cond.ci_bootstrap_low[j]),
                "conditional_logit_ci_high": float(cond.ci_bootstrap_high[j]),
                "conditional_logit_n_discordant": cond.n_discordant,
                "max_abs_smd_matched_sample": max_smd,
                "balance_note": "matched-sample SMD is unchanged by regression adjustment; the model adjusts linearly within observed overlap and does not rebalance the sample",
                "r2_within": fit.r2_within,
                "condition_number": fit.condition_number,
                "residual_sd": fit.residual_sd,
                "pairs_per_parameter": fit.n_pairs / max(1, len(covariates) + 1),
                "missing_rows_excluded": fit.missing_rows_excluded,
                "uncertainty_note": "primary CI = exposed-grid percentile bootstrap; twoway analytic where grid roles differ",
            }
        )
        for _, row in fit.table().iterrows():
            coefficient_rows.append(
                {
                    "analysis_set": set_name,
                    "model": model_name,
                    "term": row["term"],
                    "estimate": row["estimate"],
                    "std_error_oneway": row["std_error_oneway"],
                    "ci_low_oneway": row["ci_low_oneway"],
                    "ci_high_oneway": row["ci_high_oneway"],
                    "std_error_twoway": row["std_error_twoway"],
                    "ci_low_twoway": row["ci_low_twoway"],
                    "ci_high_twoway": row["ci_high_twoway"],
                    "n_events": row["n_events"],
                    "n_pairs": row["n_pairs"],
                    "n_clusters": row["n_clusters"],
                }
            )
        for _, row in cond.table().iterrows():
            conditional_rows.append(
                {
                    "analysis_set": set_name,
                    "model": model_name,
                    **row.to_dict(),
                }
            )
        diagnostics_rows.append(
            {
                "analysis_set": set_name,
                "model": model_name,
                "n_pairs": fit.n_pairs,
                "n_events": fit.n_events,
                "n_clusters": fit.n_clusters,
                "n_control_clusters": fit.n_control_clusters,
                "n_discordant": fit.n_discordant,
                "n_concordant": fit.n_pairs - fit.n_discordant,
                "discordant_fraction": fit.n_discordant / fit.n_pairs,
                "condition_number": fit.condition_number,
                "r2_within": fit.r2_within,
                "residual_sd": fit.residual_sd,
                "pairs_per_parameter": fit.n_pairs / max(1, len(covariates) + 1),
                "max_abs_smd_matched_sample": max_smd,
                "conditional_logit_converged": cond.converged,
                "bootstrap_draws": int(len(fit.bootstrap_draws)),
                "missing_rows_excluded": fit.missing_rows_excluded,
            }
        )
    return (
        pd.DataFrame(adjustment_rows),
        pd.DataFrame(coefficient_rows),
        pd.DataFrame(conditional_rows),
        pd.DataFrame(diagnostics_rows),
    )


def covariate_overlap(d: pd.DataFrame) -> pd.DataFrame:
    """Per-covariate overlap and remaining imbalance in the matched sample."""
    exposed = d.drop_duplicates("exposed_event_key")
    control = d.drop_duplicates("control_event_key")
    rows = []
    for covariate in config.BALANCE_COVARIATES:
        a = exposed[f"exposed_{covariate}"].dropna()
        b = control[f"control_{covariate}"].dropna()
        diff = a.to_numpy() - b.to_numpy() if len(a) == len(b) else np.array([])
        pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2.0)
        rows.append(
            {
                "covariate": covariate,
                "n_exposed_unique": int(len(a)),
                "n_control_unique": int(len(b)),
                "mean_exposed": float(a.mean()),
                "mean_control": float(b.mean()),
                "sd_exposed": float(a.std(ddof=1)),
                "sd_control": float(b.std(ddof=1)),
                "mean_within_pair_difference": float(diff.mean()) if len(diff) else np.nan,
                "sd_within_pair_difference": float(diff.std(ddof=1)) if len(diff) > 1 else np.nan,
                "pct_pairs_nonzero_difference": float((np.abs(diff) > 1e-12).mean() * 100) if len(diff) else np.nan,
                "min_within_pair_difference": float(diff.min()) if len(diff) else np.nan,
                "max_within_pair_difference": float(diff.max()) if len(diff) else np.nan,
                "smd_after": float((a.mean() - b.mean()) / pooled) if pooled > 0 else np.nan,
            }
        )
    return pd.DataFrame(rows)


def time_to_recovery_verification(
    within: pd.DataFrame, v1_effects: pd.DataFrame
) -> pd.DataFrame:
    from ..experiment_a import _time_row

    result = _time_row(within, "ndvi", config.WITHIN_SET, "POOLED")
    expected = v1_effects[
        (v1_effects["set"] == config.WITHIN_SET)
        & (v1_effects["basin"] == "POOLED")
        & (v1_effects["outcome"] == "rec_time_ndvi")
    ].iloc[0]
    rows = [
        {
            "quantity": "discrete_time_hazard_or",
            "v1": float(expected["effect"]),
            "reproduced": float(result["effect"]),
            "match": bool(abs(float(expected["effect"]) - float(result["effect"])) < 1e-12),
        },
        {
            "quantity": "ci_low",
            "v1": float(expected["ci_low"]),
            "reproduced": float(result["ci_low"]),
            "match": bool(abs(float(expected["ci_low"]) - float(result["ci_low"])) < 1e-12),
        },
        {
            "quantity": "ci_high",
            "v1": float(expected["ci_high"]),
            "reproduced": float(result["ci_high"]),
            "match": bool(abs(float(expected["ci_high"]) - float(result["ci_high"])) < 1e-12),
        },
        {
            "quantity": "n_pairs_complete",
            "v1": int(expected["n_pairs_complete"]),
            "reproduced": int(result["n_pairs_complete"]),
            "match": int(expected["n_pairs_complete"]) == int(result["n_pairs_complete"]),
        },
        {
            "quantity": "censored_exposed",
            "v1": int(expected["n_censored_exposed"]),
            "reproduced": int(result["n_censored_exposed"]),
            "match": int(expected["n_censored_exposed"]) == int(result["n_censored_exposed"]),
        },
        {
            "quantity": "censored_control",
            "v1": int(expected["n_censored_control"]),
            "reproduced": int(result["n_censored_control"]),
            "match": int(expected["n_censored_control"]) == int(result["n_censored_control"]),
        },
    ]
    out = pd.DataFrame(rows)
    out["interpretation"] = (
        "Discrete-time hazard odds ratio per month (months 2-6), not an odds ratio "
        "of cumulative recovery; non-recovery is administratively censored at month 6."
    )
    return out


def naive_pooled(events: pd.DataFrame, n_boot: int, seed: int) -> dict:
    """Unmatched D1-versus-D0 completion contrast with a grid-cluster CI."""
    d = events[events["eligible"] == 1].copy()
    y1 = d.loc[d["D"] == 1, config.OUTCOME].to_numpy(float)
    y0 = d.loc[d["D"] == 0, config.OUTCOME].to_numpy(float)
    values = np.concatenate([y1, y0])
    groups = np.concatenate(
        [
            d.loc[d["D"] == 1, "grid_key"].to_numpy(),
            d.loc[d["D"] == 0, "grid_key"].to_numpy(),
        ]
    )
    rng = np.random.default_rng(seed)
    codes, uniques = pd.factorize(groups, sort=True)
    rows_by_group = [np.where(codes == i)[0] for i in range(len(uniques))]
    is_d1 = np.concatenate([np.ones(len(y1)), np.zeros(len(y0))])
    diff_draws = []
    for _ in range(n_boot):
        chosen = rng.integers(0, len(uniques), len(uniques))
        rows = np.concatenate([rows_by_group[i] for i in chosen])
        yy = values[rows]
        dd = is_d1[rows]
        if dd.sum() and (1 - dd).sum():
            diff_draws.append(float(yy[dd == 1].mean() - yy[dd == 0].mean()))
    diff_draws = np.asarray(diff_draws)
    rd = float(y1.mean() - y0.mean())
    return {
        "n_events": len(d),
        "n_D1": len(y1),
        "n_D0": len(y0),
        "n_grids": int(d["grid_key"].nunique()),
        "exposed_completion": float(y1.mean()),
        "control_completion": float(y0.mean()),
        "risk_difference": rd,
        "ci_low": float(np.quantile(diff_draws, 0.025)),
        "ci_high": float(np.quantile(diff_draws, 0.975)),
        "p_value": min(
            1.0,
            2.0
            * min(float((diff_draws >= 0).mean()), float((diff_draws <= 0).mean())),
        ),
        "bootstrap_draws": int(len(diff_draws)),
    }
