"""Analysis C — spatial versus longitudinal decomposition."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def _row_from_adjustment(
    adj: pd.DataFrame,
    set_name: str,
    model: str,
    comparison: str,
    limitations: str,
) -> dict:
    row = adj[(adj["analysis_set"] == set_name) & (adj["model"] == model)].iloc[0]
    return {
        "comparison": comparison,
        "estimand": row["estimand_population"],
        "analysis_set": set_name,
        "model": model,
        "n_events": int(row["n_events"]),
        "n_pairs": int(row["n_pairs"]),
        "n_unique_grids": int(row["n_unique_exposed_grids"]),
        "covariates": row["covariates"],
        "max_abs_smd_matched_sample": float(row["max_abs_smd_matched_sample"]),
        "risk_difference": float(row["risk_difference"]),
        "ci_low": float(row["ci_low"]),
        "ci_high": float(row["ci_high"]),
        "p_value": float(row["p_value"]),
        "conditional_logit_or": float(row["conditional_logit_or"]),
        "conditional_logit_ci_low": float(row["conditional_logit_ci_low"]),
        "conditional_logit_ci_high": float(row["conditional_logit_ci_high"]),
        "interpretation_limitations": limitations,
    }


def decomposition(
    naive: dict,
    adjustment: pd.DataFrame,
    balance: pd.DataFrame,
) -> pd.DataFrame:
    crude_max = float(balance["crude_smd_D1_minus_D0"].abs().max())
    rows = [
        {
            "comparison": "Naive pooled D1 vs D0",
            "estimand": "unmatched difference across all eligible events",
            "analysis_set": "all_eligible",
            "model": "None",
            "n_events": naive["n_events"],
            "n_pairs": 0,
            "n_unique_grids": naive["n_grids"],
            "covariates": "none",
            "max_abs_smd_matched_sample": crude_max,
            "risk_difference": naive["risk_difference"],
            "ci_low": naive["ci_low"],
            "ci_high": naive["ci_high"],
            "p_value": naive["p_value"],
            "conditional_logit_or": np.nan,
            "conditional_logit_ci_low": np.nan,
            "conditional_logit_ci_high": np.nan,
            "interpretation_limitations": (
                "Unadjusted; D1 events differ in severity, duration, timing and grid. "
                "Not a matched contrast and not causal."
            ),
        },
        _row_from_adjustment(
            adjustment,
            config.BETWEEN_SET,
            "Model 0",
            "Between-grid matched, unadjusted",
            "Different grids within the same basin; grid-invariant differences are not absorbed. "
            "Balance is close to the 0.10 target but unmeasured spatial confounding remains.",
        ),
        _row_from_adjustment(
            adjustment,
            config.WITHIN_SET,
            "Model 0",
            "Within-grid matched, unadjusted",
            "Same physical grid on both sides, but the matched sample is unbalanced on duration, "
            "gap and year; the contrast is restricted to grids with both D levels.",
        ),
        _row_from_adjustment(
            adjustment,
            config.WITHIN_SET,
            "Model 1",
            "Within-grid adjusted, Model 1",
            "Adjusts measured current-event duration, year, severity and season. Does not fix "
            "unmeasured time-varying confounding or the selected, unbalanced pair sample.",
        ),
        _row_from_adjustment(
            adjustment,
            config.WITHIN_SET,
            "Model 2",
            "Within-grid adjusted, Model 2",
            "Adds inter-event gap. Gap may lie on the inherited-state/event-timing pathway, so this "
            "changes the estimand toward a direct contrast and is not a clean confounder adjustment.",
        ),
        _row_from_adjustment(
            adjustment,
            config.ALL_PAIRS_SET,
            "Model 0",
            "Preferred all-pairs, unadjusted",
            "Mixture of within- and between-grid pairs, dominated by between-grid pairs. It is the "
            "pre-specified preferred set but is not a single homogeneous design.",
        ),
    ]
    return pd.DataFrame(rows)


def sensitivity_decomposition(adjustment: pd.DataFrame) -> pd.DataFrame:
    """Model 0–3 results for every frozen set, with the between-grid caveat."""
    rows = []
    for set_name in config.ALL_SETS:
        sub = adjustment[adjustment["analysis_set"] == set_name]
        for _, row in sub.iterrows():
            rows.append(
                {
                    "analysis_set": set_name,
                    "set_role": row["set_role"],
                    "estimand_population": row["estimand_population"],
                    "model": row["model"],
                    "covariates": row["covariates"],
                    "n_pairs": row["n_pairs"],
                    "n_events": row["n_events"],
                    "n_unique_exposed_grids": row["n_unique_exposed_grids"],
                    "n_unique_control_grids": row["n_unique_control_grids"],
                    "risk_difference": row["risk_difference"],
                    "ci_low": row["ci_low"],
                    "ci_high": row["ci_high"],
                    "p_value": row["p_value"],
                    "analytic_twoway_ci_low": row["analytic_twoway_ci_low"],
                    "analytic_twoway_ci_high": row["analytic_twoway_ci_high"],
                    "max_abs_smd_matched_sample": row["max_abs_smd_matched_sample"],
                    "estimand_note": (
                        "No within-grid 0.50 SD or 1:3 sensitivity pair file exists in v1; these "
                        "rows are between-grid sensitivities and are not substitutes for A1."
                        if set_name in config.SENSITIVITY_SETS
                        else ""
                    ),
                }
            )
    return pd.DataFrame(rows)
