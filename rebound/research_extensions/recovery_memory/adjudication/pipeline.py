"""End-to-end v1.1 adjudication pipeline.

Run from the repository root:

    .venv/bin/python -m rebound.research_extensions.recovery_memory.adjudication.pipeline

It reads only frozen implementation_v1 outputs and writes only under
``results/research_extensions/recovery_memory/implementation_v1_1/``.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import analysis_a, analysis_b, analysis_c, config, data, figures, manifests


def _write_csv(df: pd.DataFrame, name: str) -> None:
    config.OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(config.OUT / name, index=False)
    print(f"wrote {name}: {df.shape[0]} rows x {df.shape[1]} cols")


def _write_json(obj, name: str) -> None:
    config.OUT.mkdir(parents=True, exist_ok=True)
    path = config.OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str))


def _reconcile_patterns(patterns: pd.DataFrame, v1_patterns: pd.DataFrame) -> pd.DataFrame:
    order = [name for name, _ in config.PATTERNS]
    ours = (
        patterns.groupby("pattern").size().reindex(order, fill_value=0).astype(int)
    )
    expected = (
        v1_patterns[v1_patterns["basin"] == "POOLED"]
        .set_index("pattern")["n"]
        .reindex(order)
    )
    rows = []
    for name in order:
        rows.append(
            {
                "pattern": name,
                "v1_n": int(expected.loc[name]),
                "adjudication_n": int(ours.loc[name]),
                "match": int(expected.loc[name]) == int(ours.loc[name]),
            }
        )
    rows.append(
        {
            "pattern": "TOTAL",
            "v1_n": int(expected.sum()),
            "adjudication_n": int(ours.sum()),
            "match": int(expected.sum()) == int(ours.sum()),
        }
    )
    return pd.DataFrame(rows)


def _reconcile_ordering(ordering: pd.DataFrame, patterns: pd.DataFrame) -> pd.DataFrame:
    pooled = ordering[ordering["basin"] == "POOLED"]
    expected_pooled = int((patterns["all3_rec_time"] == 1).sum())
    rows = [
        {
            "check": "all_three_ordering_total",
            "expected": expected_pooled,
            "observed": int(pooled["n"].sum()),
        },
        {
            "check": "all_three_distinct_categories",
            "expected": 13,
            "observed": int(pooled["order_category"].nunique()),
        },
    ]
    for basin in config.BASINS:
        sub = ordering[ordering["basin"] == basin]
        expected = int(
            (
                (patterns["basin"] == basin)
                & (patterns["all3_rec_time"] == 1)
            ).sum()
        )
        rows.append(
            {
                "check": f"{basin}_ordering_total",
                "expected": expected,
                "observed": int(sub["n"].sum()),
            }
        )
    out = pd.DataFrame(rows)
    out["match"] = out["expected"] == out["observed"]
    return out


def main() -> int:
    start = time.time()
    config.OUT.mkdir(parents=True, exist_ok=True)
    (config.OUT / "figures").mkdir(parents=True, exist_ok=True)
    (config.OUT / "datasets").mkdir(parents=True, exist_ok=True)

    print("Verifying immutable implementation_v1 ...")
    immut_before = data.verify_immutable_v1()
    if not immut_before["immutable"]:
        raise RuntimeError(f"implementation_v1 is not intact: {immut_before}")
    print(f"  {immut_before['n_outputs']} v1 outputs verified")

    print("Loading frozen v1 inputs ...")
    v1 = data.load_v1()
    events = v1["events"]
    pairs = data.attach_event_fields(v1["pairs"], events)
    within = data.within_pairs(v1["pairs"], events)

    print("Reconstructing and verifying the 363 within-grid pairs ...")
    verification = analysis_a.verify_pairs(within, events, v1["effects"])
    _write_csv(verification, "within_grid_pair_verification.csv")
    if not bool(verification["match"].all()):
        raise RuntimeError("Within-grid pair reconstruction failed; stop and investigate.")
    _write_csv(analysis_a.covariate_overlap(within), "within_grid_covariate_overlap.csv")

    print("Recomputing balance ...")
    balance = analysis_a.balance_table(events, pairs, config.ALL_SETS)
    _write_csv(balance, "balance_recomputed.csv")
    v1_balance = v1["balance"]
    for set_name in (config.WITHIN_SET, config.BETWEEN_SET):
        for cov in config.BALANCE_COVARIATES:
            expected = v1_balance[
                (v1_balance["set"] == set_name)
                & (v1_balance["basin"] == "POOLED")
                & (v1_balance["covariate"] == cov)
            ]["smd_after"]
            ours = balance.loc[balance["covariate"] == cov, f"{set_name}_smd_after"]
            if len(expected) and len(ours):
                if abs(float(expected.iloc[0]) - float(ours.iloc[0])) > 1e-9:
                    raise RuntimeError(
                        f"Balance mismatch for {set_name} {cov}: "
                        f"{expected.iloc[0]} vs {ours.iloc[0]}"
                    )

    print("Fitting nested adjustment models for every frozen set ...")
    adjustments = []
    coefficients = []
    conditional = []
    diagnostics = []
    for set_index, set_name in enumerate(config.ALL_SETS):
        print(f"  {set_name} ...")
        adj, coef, cond, diag = analysis_a.run_adjustment(
            pairs,
            events,
            set_name,
            n_boot=config.BOOTSTRAP,
            seed=config.SEED + 1000 * set_index,
        )
        adjustments.append(adj)
        coefficients.append(coef)
        conditional.append(cond)
        diagnostics.append(diag)
    adjustment = pd.concat(adjustments, ignore_index=True)
    coefficient_table = pd.concat(coefficients, ignore_index=True)
    conditional_table = pd.concat(conditional, ignore_index=True)
    diagnostics_table = pd.concat(diagnostics, ignore_index=True)

    within_adjustment = adjustment[adjustment["analysis_set"] == config.WITHIN_SET].copy()
    _write_csv(within_adjustment, "within_grid_adjustment.csv")
    _write_csv(
        coefficient_table[
            coefficient_table["analysis_set"] == config.WITHIN_SET
        ],
        "within_grid_adjustment_coefficients.csv",
    )
    _write_csv(
        conditional_table[
            conditional_table["analysis_set"] == config.WITHIN_SET
        ],
        "within_grid_conditional_logit.csv",
    )
    _write_csv(
        diagnostics_table[diagnostics_table["analysis_set"] == config.WITHIN_SET],
        "within_grid_model_diagnostics.csv",
    )
    _write_csv(adjustment, "adjustment_sensitivity.csv")
    _write_csv(coefficient_table, "adjustment_sensitivity_coefficients.csv")
    _write_csv(conditional_table, "adjustment_sensitivity_conditional_logit.csv")

    print("Computing naive pooled comparison ...")
    naive = analysis_a.naive_pooled(events, config.BOOTSTRAP, config.SEED + 91)
    _write_csv(pd.DataFrame([naive]), "naive_pooled_comparison.csv")

    print("Verifying the v1 time-to-recovery odds-ratio interpretation ...")
    ttr = analysis_a.time_to_recovery_verification(within, v1["effects"])
    _write_csv(ttr, "time_to_recovery_verification.csv")
    if not bool(ttr["match"].all()):
        raise RuntimeError("v1 time-to-recovery result did not reproduce.")

    print("Building spatial-longitudinal decomposition ...")
    decomposition = analysis_c.decomposition(naive, adjustment, balance)
    _write_csv(decomposition, "spatial_longitudinal_decomposition.csv")
    sensitivity = analysis_c.sensitivity_decomposition(adjustment)
    _write_csv(sensitivity, "sensitivity_decomposition.csv")

    print("Building eight-pattern recovery atlas ...")
    patterns = analysis_b.pattern_frame(events)
    pattern_reconciliation = _reconcile_patterns(patterns, v1["patterns"])
    _write_csv(pattern_reconciliation, "pattern_count_reconciliation.csv")
    denominator_reconciliation = pd.DataFrame(
        [
            {
                "quantity": "eligible_events_all_three_flags_observed",
                "n": int(len(patterns)),
                "note": "denominator for the eight mutually exclusive patterns",
            },
            {
                "quantity": "all_three_recovered_subset",
                "n": int((patterns["all3_rec_time"] == 1).sum()),
                "note": "the 7,137 all-three-recovery-time set; equals the all_recovered pattern",
            },
            {
                "quantity": "not_all_three_recovered",
                "n": int((patterns["all3_rec_time"] != 1).sum()),
                "note": "the other seven patterns; not part of the 7,137 all-three set",
            },
            {
                "quantity": "pattern_sum",
                "n": int(len(patterns)),
                "note": "must equal eligible events, not 7,137",
            },
        ]
    )
    _write_csv(denominator_reconciliation, "pattern_denominator_reconciliation.csv")
    if not bool(pattern_reconciliation["match"].all()):
        raise RuntimeError("Pattern counts do not reconcile with v1.")
    pooled_patterns, basin_patterns = analysis_b.pattern_summary(
        patterns, n_boot=config.BOOTSTRAP, seed=config.SEED + 31
    )
    _write_csv(pooled_patterns, "recovery_ordering_patterns.csv")
    _write_csv(basin_patterns, "basin_pattern_distribution.csv")
    association = basin_patterns[
        [
            "basin",
            "basin_label",
            "pattern",
            "pattern_label",
            "n",
            "n_D1",
            "n_D0",
            "pct_of_pattern_D1",
            "pct_of_pattern_D1_ci_low",
            "pct_of_pattern_D1_ci_high",
            "risk_difference_D1_minus_D0",
            "risk_difference_ci_low",
            "risk_difference_ci_high",
            "rrr_vs_all_recovered_D1_vs_D0",
            "rrr_ci_low",
            "rrr_ci_high",
            "bootstrap_draws",
        ]
    ]
    _write_csv(association, "pattern_d_association.csv")
    multinomial = analysis_b.multinomial_association(patterns).rename(
        columns={"pattern_vs_reference": "pattern_vs_all_recovered"}
    )
    _write_csv(multinomial, "pattern_d_multinomial.csv")
    v1_multinomial = pd.read_csv(
        config.V1 / "tables" / "experiment_b_multinomial.csv"
    )
    reconciliation = multinomial.merge(
        v1_multinomial[
            ["pattern_vs_all_recovered", "odds_ratio", "ci_low_odds_ratio", "ci_high_odds_ratio"]
        ].rename(
            columns={
                "odds_ratio": "v1_reported_odds_ratio",
                "ci_low_odds_ratio": "v1_ci_low",
                "ci_high_odds_ratio": "v1_ci_high",
            }
        ),
        on="pattern_vs_all_recovered",
        how="left",
    )
    reconciliation["ratio_v1_to_identified"] = (
        reconciliation["v1_reported_odds_ratio"] / reconciliation["odds_ratio"]
    )
    reconciliation["note"] = (
        "v1 reported non-identified sklearn multinomial coefficients. The identified "
        "contrast is the difference from the reference-class coefficient; v1.1 "
        "recomputes it directly with the reference class fixed at zero."
    )
    _write_csv(reconciliation, "v1_multinomial_reconciliation.csv")

    print("Building all-three recovery-ordering atlas ...")
    ordering = analysis_b.all_three_ordering(
        patterns, n_boot=config.BOOTSTRAP, seed=config.SEED + 41
    )
    ordering_reconciliation = _reconcile_ordering(ordering, patterns)
    _write_csv(ordering_reconciliation, "ordering_count_reconciliation.csv")
    _write_csv(ordering, "all_three_recovery_order.csv")
    ordering_summary = analysis_b.ordering_summary(ordering)
    _write_csv(ordering_summary, "all_three_ordering_summary.csv")

    print("Saving analysis datasets ...")
    within.to_parquet(config.OUT / "datasets" / "within_grid_pairs.parquet", index=False)
    long_within = data.pair_long(
        within,
        ["stress_duration_months", "year", "S_z", "month_start", "gap_months", "pre12_obs"],
    )
    long_within.to_parquet(
        config.OUT / "datasets" / "within_grid_pair_long.parquet", index=False
    )
    patterns[
        [
            "basin",
            "grid_key",
            "event_key",
            "event_id",
            "D",
            "S_z",
            "stress_duration_months",
            "gap_months",
            "year",
            "month_start",
            "pattern",
            "recovery_achieved_ndvi",
            "recovery_achieved_lst",
            "recovery_achieved_sm",
            "rec_time_ndvi",
            "rec_time_lst",
            "rec_time_sm",
            "all3_rec_time",
        ]
    ].to_parquet(config.OUT / "datasets" / "pattern_events.parquet", index=False)

    print("Drawing figures ...")
    figures.adjusted_within_figure(
        adjustment, config.OUT / "figures" / "fig1_adjusted_within_grid.png"
    )
    figures.pattern_figure(
        pooled_patterns, config.OUT / "figures" / "fig2_recovery_patterns.png"
    )
    figures.basin_pattern_figure(
        basin_patterns, config.OUT / "figures" / "fig3_basin_patterns.png"
    )
    figures.decomposition_figure(
        decomposition, config.OUT / "figures" / "fig4_spatial_longitudinal.png"
    )
    figures.ordering_figure(
        ordering, config.OUT / "figures" / "fig5_all_three_recovery_order.png"
    )

    print("Verifying v1 is still intact ...")
    immut_after = data.verify_immutable_v1()
    if not immut_after["immutable"]:
        raise RuntimeError(f"implementation_v1 changed during analysis: {immut_after}")

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "extension": "implementation_v1_1",
        "runtime_seconds": round(time.time() - start, 1),
        "seed": config.SEED,
        "bootstrap_draws": config.BOOTSTRAP,
        "immutable_v1": immut_after,
        "within_grid_pairs": {
            "n_pairs": int(len(within)),
            "n_exposed_events": int(within["exposed_event_key"].nunique()),
            "n_control_events": int(within["control_event_key"].nunique()),
            "n_unique_grids": int(within["exposed_grid_key"].nunique()),
            "n_discordant_pairs": int(
                (
                    within["exposed_recovery_achieved_ndvi"]
                    != within["control_recovery_achieved_ndvi"]
                ).sum()
            ),
            "exposed_completion": float(
                within["exposed_recovery_achieved_ndvi"].mean()
            ),
            "control_completion": float(
                within["control_recovery_achieved_ndvi"].mean()
            ),
        },
        "within_grid_adjusted": within_adjustment[
            [
                "model",
                "risk_difference",
                "ci_low",
                "ci_high",
                "p_value",
                "conditional_logit_or",
                "conditional_logit_ci_low",
                "conditional_logit_ci_high",
                "analytic_twoway_ci_low",
                "analytic_twoway_ci_high",
                "max_abs_smd_matched_sample",
                "r2_within",
                "condition_number",
            ]
        ].to_dict(orient="records"),
        "naive_pooled": naive,
        "time_to_recovery_verification": ttr.to_dict(orient="records"),
        "decomposition": decomposition.to_dict(orient="records"),
        "patterns": {
            "denominator": int(len(patterns)),
            "all_recovered": int((patterns["pattern"] == "all_recovered").sum()),
            "counts": pooled_patterns[
                ["pattern", "n", "pct_of_eligible", "risk_difference_D1_minus_D0"]
            ].to_dict(orient="records"),
            "reconciliation": pattern_reconciliation.to_dict(orient="records"),
            "denominator_reconciliation": denominator_reconciliation.to_dict(orient="records"),
            "v1_multinomial_reconciliation": reconciliation.to_dict(orient="records"),
        },
        "all_three_ordering": {
            "denominator": int(
                ordering.loc[ordering["basin"] == "POOLED", "n"].sum()
            ),
            "summary": ordering_summary.to_dict(orient="records"),
            "reconciliation": ordering_reconciliation.to_dict(orient="records"),
        },
        "notes": [
            "All estimates are associational; no causal or mechanistic claim is made.",
            "The eight patterns are defined on all 13,123 eligible events; the 7,137 all-three set is the all_recovered pattern.",
            "No within-grid 0.50 SD or 1:3 sensitivity pair set exists in v1; between-grid sensitivities are labelled as such.",
            "v1 multinomial ORs used non-identified sklearn coefficients; identified contrasts are recomputed here.",
        ],
    }
    _write_json(summary, "models/summary.json")

    print("Writing manifests ...")
    manifests.build_all()
    print(f"Done in {summary['runtime_seconds']}s")
    print(f"Outputs: {config.OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
