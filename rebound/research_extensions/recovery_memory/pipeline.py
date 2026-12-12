"""End-to-end pipeline for the Recovery Memory & Twin-Drought extension.

Run from the repository root:

    .venv/bin/python -m rebound.research_extensions.recovery_memory.pipeline

It reads only the immutable corrected outputs and writes only under
``results/research_extensions/recovery_memory/implementation_v1/``.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import config, data, experiment_a, experiment_b, experiment_c, experiment_d, figures, matching, phase_space, manifests
from .stats import smd


def _write_table(df: pd.DataFrame, name: str) -> None:
    (config.OUT / "tables").mkdir(parents=True, exist_ok=True)
    df.to_csv(config.OUT / "tables" / name, index=False)
    print(f"wrote tables/{name}: {df.shape[0]} rows")


def _save_json(obj, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str))


def sample_flow(events: pd.DataFrame, integrity: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        d = events if basin == "POOLED" else events[events["basin"] == basin]
        el = d[d["eligible"] == 1]
        rows.append(
            {
                "basin": basin,
                "grids_stage3": int(d["grid_key"].nunique()),
                "grid_events": len(d),
                "assessable": int((d["event_assessable"] == 1).sum()),
                "prior_known": int((d["prior_known_pre"] == 1).sum()),
                "eligible": int((d["eligible"] == 1).sum()),
                "D1_unresolved": int((el["D"] == 1).sum()),
                "D0_recovered": int((el["D"] == 0).sum()),
                "unknown_inherited": int((d["inherited_state"] == "unknown").sum()),
                "all3_recovery_time": int((el["all3_rec_time"] == 1).sum()),
                "ndvi_recovered": int((el["recovery_achieved_ndvi"] == 1).sum()),
                "ndvi_not_recovered_censored": int((el["recovery_achieved_ndvi"] == 0).sum()),
                "coverage": config.COVERAGE[basin] if basin != "POOLED" else "six-basin pooled (Mahanadi pilot)",
            }
        )
    return pd.DataFrame(rows)


def reconciliation(events: pd.DataFrame) -> pd.DataFrame:
    feas = pd.read_csv(config.FEASIBILITY / "sample_size_and_coverage.csv")
    ours = sample_flow(events, pd.DataFrame())
    pooled_ours = ours[ours["basin"] == "POOLED"].iloc[0]
    pooled_feas = feas[feas["basin"] == "POOLED"].iloc[0]
    pairs = [
        ("eligible_current_assessable", int(pooled_ours["eligible"]), int(pooled_feas["eligible_current_assessable"])),
        ("inherited_deficit_D1", int(pooled_ours["D1_unresolved"]), int(pooled_feas["inherited_deficit_D1"])),
        ("inherited_no_deficit_D0", int(pooled_ours["D0_recovered"]), int(pooled_feas["inherited_no_deficit_D0"])),
        ("all3_recovery_time", int(pooled_ours["all3_recovery_time"]), int(pooled_feas["all3_recovery_time"])),
        ("grid_events", int(pooled_ours["grid_events"]), int(pooled_feas["grid_events"])),
        ("assessable", int(pooled_ours["assessable"]), int(pooled_feas["assessable_events"])),
        ("prior_known", int(pooled_ours["prior_known"]), int(pooled_feas["prior_known_pre"])),
    ]
    rows = [
        {"quantity": name, "reproduced": got, "feasibility": expected, "match": got == expected}
        for name, got, expected in pairs
    ]
    return pd.DataFrame(rows)


def main() -> int:
    start = time.time()
    for sub in ("datasets", "tables", "models", "figures", "dashboard"):
        (config.OUT / sub).mkdir(parents=True, exist_ok=True)

    print("Building event history from immutable Layer 0/1 outputs ...")
    events, trajectories, integrity = data.build_all()
    print(f"  events={len(events)} eligible={int(events['eligible'].sum())}")

    # Grid coordinates are structural (lat/lon only); no outcome-derived feature.
    s3 = pd.read_csv(config.STAGE3 / "stage3_grid_features.csv", usecols=["basin", "grid_id", "lat", "lon"])
    events = events.merge(s3, on=["basin", "grid_id"], how="left", suffixes=("", "_stage3"))

    rec = reconciliation(events)
    _write_table(rec, "feasibility_reconciliation.csv")
    if not bool(rec["match"].all()):
        raise RuntimeError("Feasibility counts were not reproduced; stop and investigate.\n" + rec.to_string(index=False))

    eligible = events[events["eligible"] == 1].copy()
    eligible = matching.add_strata(eligible)

    # ------------------------------------------------------------------
    # Core datasets
    # ------------------------------------------------------------------
    event_cols = [
        "basin", "grid_id", "grid_key", "event_key", "event_id",
        "stress_start_date", "stress_end_date", "recovery_window_start", "recovery_window_end",
        "recovery_window_months", "event_status", "event_assessable", "prior_known_pre",
        "inherited_state", "D", "eligible", "prev_event_id", "prev_event_key", "prev_event_assessable",
        "prev_recovery_achieved_ndvi", "prev_recovery_window_end", "prev_max_srri",
        "prior_max_srri", "gap_months", "S_z", "max_csi_stress", "stress_duration_months",
        "pre12_obs", "post6_obs", "year", "month_start", "lat", "lon",
        "rec_time_ndvi", "rec_time_lst", "rec_time_sm", "rec_time_gap",
        "all3_rec_time", "all3_recovered", "any_recovered",
        "recovery_achieved_ndvi", "recovery_achieved_lst", "recovery_achieved_sm",
        "persistent_degradation_ndvi", "persistent_degradation_lst", "persistent_degradation_sm",
        "false_recovery_ndvi", "false_recovery_lst", "false_recovery_sm",
        "max_srri", "mean_srri", "max_rdi_ndvi", "max_rdi_lst", "max_rdi_sm",
        "pre_ndvi_aligned", "pre_lst_aligned", "pre_sm_aligned",
    ]
    event_cols = [c for c in event_cols if c in events.columns]
    events[event_cols].to_parquet(config.OUT / "datasets" / "event_history.parquet", index=False)
    eligible[event_cols + ["stratum", "S_z_q", "lat_q", "lon_q"]].to_parquet(
        config.OUT / "datasets" / "inherited_state.parquet", index=False
    )

    outcome_cols = [
        "event_key", "basin", "grid_key", "grid_id", "event_id", "D", "inherited_state",
        "S_z", "max_csi_stress", "stress_duration_months", "gap_months", "pre12_obs",
        "year", "month_start",
        "recovery_achieved_ndvi", "recovery_achieved_lst", "recovery_achieved_sm",
        "rec_time_ndvi", "rec_time_lst", "rec_time_sm", "rec_time_gap", "all3_rec_time",
        "max_srri", "mean_srri",
        "persistent_degradation_ndvi", "persistent_degradation_lst", "persistent_degradation_sm",
    ]
    eligible[outcome_cols].to_parquet(config.OUT / "datasets" / "recovery_outcomes.parquet", index=False)
    trajectories.to_parquet(config.OUT / "datasets" / "trajectories.parquet", index=False)

    # ------------------------------------------------------------------
    # Experiment A
    # ------------------------------------------------------------------
    print("Experiment A: matching ...")
    within_pairs, within_diag = matching.within_grid_match(eligible)
    between_pairs, between_diag = matching.between_grid_match(eligible)
    loose_pairs, _ = matching.between_grid_match(
        eligible, caliper=config.SENSITIVITY_CALIPER_SD, set_name="A2_sens_caliper_0.50"
    )
    repl_pairs, _ = matching.between_grid_match(
        eligible,
        caliper=config.CALIPER_SD,
        ratio=config.SENSITIVITY_RATIO,
        with_replacement=True,
        set_name="A2_sens_1to3_replacement",
    )
    all_pairs = matching.compose_all_pairs(within_pairs, between_pairs)

    pairs_by_set = {
        "A_all_primary": all_pairs,
        "A1_within_primary": within_pairs,
        "A2_between_primary": between_pairs,
        "A2_sens_caliper_0.50": loose_pairs,
        "A2_sens_1to3_replacement": repl_pairs,
    }
    print("  pairs:", {k: len(v) for k, v in pairs_by_set.items()})

    a_out = experiment_a.run(events, pairs_by_set)
    _write_table(a_out["effects"], "experiment_a_effects.csv")
    _write_table(a_out["km"], "experiment_a_km.csv")

    a_bal = []
    for set_name, pairs in pairs_by_set.items():
        if pairs.empty:
            continue
        b = matching.balance_table(events, pairs)
        b["set"] = set_name
        a_bal.append(b)
    a_balance = pd.concat(a_bal, ignore_index=True)
    _write_table(a_balance, "experiment_a_balance.csv")

    match_counts = experiment_a.matching_diagnostics(
        eligible, within_pairs, between_pairs, within_diag, between_diag
    )
    _write_table(match_counts, "experiment_a_matching_counts.csv")
    exposure_sensitivity = experiment_a.exposure_definition_sensitivity(events)
    _write_table(exposure_sensitivity, "experiment_a_exposure_sensitivity.csv")

    pair_frames = []
    for set_name, pairs in pairs_by_set.items():
        if pairs.empty:
            continue
        attached = experiment_a.attach_outcomes(pairs, events)
        attached["set"] = set_name
        pair_frames.append(attached)
    pairs_all = pd.concat(pair_frames, ignore_index=True)
    pairs_all.to_parquet(config.OUT / "datasets" / "matched_pairs.parquet", index=False)

    # Dashboard pairs: primary sets only, with compact metadata.
    dash = pairs_all[pairs_all["set"].isin(["A_all_primary", "A1_within_primary", "A2_between_primary"])].copy()
    dash.to_parquet(config.OUT / "dashboard" / "pairs.parquet", index=False)

    # ------------------------------------------------------------------
    # Experiment B
    # ------------------------------------------------------------------
    print("Experiment B: decoupling ...")
    gap = experiment_b.gap_dataset(events)
    gap_dist = experiment_b.gap_distribution(gap)
    _write_table(gap_dist, "experiment_b_gap_distribution.csv")
    gap_high = experiment_b.gap_high_probability(gap)
    _write_table(gap_high, "experiment_b_gap_high_probability.csv")
    gap_models = experiment_b.gap_models(gap)
    _write_table(gap_models, "experiment_b_gap_models.csv")
    ordered = experiment_b.ordered_logit_sensitivity(gap)
    _write_table(ordered, "experiment_b_ordered_logit.csv")
    indicator_times = experiment_b.indicator_time_summary(events)
    _write_table(indicator_times, "experiment_b_indicator_times.csv")
    patterns = experiment_b.pattern_dataset(events)
    pattern_dist = experiment_b.pattern_distribution(patterns)
    _write_table(pattern_dist, "experiment_b_patterns.csv")
    multi = experiment_b.multinomial_models(patterns)
    _write_table(multi, "experiment_b_multinomial.csv")

    # ------------------------------------------------------------------
    # Experiment C
    # ------------------------------------------------------------------
    print("Experiment C: compound model ...")
    c_support = experiment_c.support_table(events)
    _write_table(c_support, "experiment_c_support.csv")
    c_models = experiment_c.run_models(events)
    _write_table(c_models, "experiment_c_models.csv")
    c_spline = experiment_c.spline_sensitivity(events)
    _write_table(c_spline, "experiment_c_spline.csv")
    c_surface = experiment_c.compound_surface(events)
    _write_table(c_surface, "experiment_c_surface.csv")

    # ------------------------------------------------------------------
    # Experiment D
    # ------------------------------------------------------------------
    print("Experiment D: validation ...")
    d_frame = experiment_d._frame(events)
    temporal = experiment_d.temporal_holdout(d_frame)
    _write_table(temporal, "experiment_d_temporal.csv")
    lobo_tab, oof = experiment_d.lobo(d_frame)
    _write_table(lobo_tab, "experiment_d_lobo.csv")
    oof_tab = experiment_d.pooled_oof_metrics(oof)
    _write_table(oof_tab, "experiment_d_oof.csv")
    perm_tab, perm_dist = experiment_d.permutation_placebo(d_frame)
    _write_table(perm_tab, "experiment_d_permutation.csv")
    pd.DataFrame({"delta_auc": perm_dist}).to_csv(config.OUT / "tables" / "experiment_d_permutation_distribution.csv", index=False)
    future = experiment_d.future_placebo(d_frame)
    _write_table(future, "experiment_d_placebos.csv")
    relation = experiment_d.next_d_relation(events)
    _write_table(relation, "experiment_d_next_d_relation.csv")
    audit = experiment_d.leakage_audit()
    _write_table(audit, "leakage_audit.csv")

    # ------------------------------------------------------------------
    # Phase space (exploratory)
    # ------------------------------------------------------------------
    print("Phase space ...")
    ps, ps_agg = phase_space.build_phase_space(trajectories, events)
    ps.to_parquet(config.OUT / "datasets" / "phase_space.parquet", index=False)
    ps.to_csv(config.OUT / "datasets" / "phase_space.csv", index=False)
    _write_table(ps_agg, "phase_space_aggregate.csv")

    # ------------------------------------------------------------------
    # Basin atlas
    # ------------------------------------------------------------------
    atlas_rows = []
    for basin in config.BASINS:
        e = events[events["basin"] == basin]
        el = e[e["eligible"] == 1]
        wp = within_pairs[within_pairs["basin"] == basin]
        bp = between_pairs[between_pairs["basin"] == basin]
        psb = ps[ps["basin"] == basin] if not ps.empty else ps
        c_int = c_models[(c_models["basin"] == basin) & (c_models["term"] == "D_x_S") & (c_models["outcome"] == "recovery_achieved_ndvi")]
        lobo_row = lobo_tab[(lobo_tab["analysis"] == f"LOBO_test_{basin}") & (lobo_tab["outcome"] == "recovery_achieved_ndvi")]
        atlas_rows.append(
            {
                "basin": basin,
                "coverage": config.COVERAGE[basin],
                "grids": int(e["grid_key"].nunique()),
                "events": len(e),
                "eligible_events": len(el),
                "recovered_history": int((el["D"] == 0).sum()),
                "unresolved_history": int((el["D"] == 1).sum()),
                "unknown_history": int((e["inherited_state"] == "unknown").sum()),
                "within_grid_pairs": len(wp),
                "within_grids": int(wp["exposed_grid_key"].nunique()) if len(wp) else 0,
                "between_grid_pairs": len(bp),
                "ndvi_completion_D1": float(el.loc[el["D"] == 1, "recovery_achieved_ndvi"].mean()) if (el["D"] == 1).any() else np.nan,
                "ndvi_completion_D0": float(el.loc[el["D"] == 0, "recovery_achieved_ndvi"].mean()) if (el["D"] == 0).any() else np.nan,
                "mean_max_srri_D1": float(el.loc[el["D"] == 1, "max_srri"].mean()) if (el["D"] == 1).any() else np.nan,
                "mean_max_srri_D0": float(el.loc[el["D"] == 0, "max_srri"].mean()) if (el["D"] == 0).any() else np.nan,
                "all3_recovery_time": int((el["all3_rec_time"] == 1).sum()),
                "phase_space_events": int(len(psb)) if not psb.empty else 0,
                "phase_space_gap_free": int(psb["complete_consecutive"].sum()) if not psb.empty else 0,
                "interaction_estimate_ndvi": float(c_int["estimate"].iloc[0]) if len(c_int) else np.nan,
                "interaction_ci_low": float(c_int["ci_low"].iloc[0]) if len(c_int) else np.nan,
                "interaction_ci_high": float(c_int["ci_high"].iloc[0]) if len(c_int) else np.nan,
                "lobo_test_auc_baseline": float(lobo_row["baseline"].iloc[0]) if len(lobo_row) else np.nan,
                "lobo_test_auc_extended": float(lobo_row["extended"].iloc[0]) if len(lobo_row) else np.nan,
            }
        )
    atlas = pd.DataFrame(atlas_rows)
    _write_table(atlas, "basin_atlas.csv")

    # ------------------------------------------------------------------
    # Figures
    # ------------------------------------------------------------------
    print("Figures ...")
    used_pair = figures.twin_event_figure(pairs_all, trajectories, config.OUT / "figures" / "fig1_twin_event.png")
    if not used_pair.empty:
        used_pair.to_csv(config.OUT / "figures" / "fig1_pair_used.csv", index=False)
    figures.within_grid_figure(pairs_all[pairs_all["set"] == "A1_within_primary"], a_out["effects"], config.OUT / "figures" / "fig2_within_grid.png")
    figures.recovery_time_figure(events, config.OUT / "figures" / "fig3_recovery_times.png")
    figures.decoupling_figure(gap_dist, pattern_dist, config.OUT / "figures" / "fig4_decoupling.png")
    figures.phase_space_figure(ps, trajectories, config.OUT / "figures" / "fig5_phase_space.png")
    figures.compound_surface_figure(c_surface, config.OUT / "figures" / "fig6_compound_surface.png")
    figures.cross_basin_forest(a_out["effects"], config.OUT / "figures" / "fig7_cross_basin.png")
    figures.inherited_state_figure(events, config.OUT / "figures" / "fig8_inherited_state.png")

    # ------------------------------------------------------------------
    # Manifests
    # ------------------------------------------------------------------
    elapsed = time.time() - start
    flow = sample_flow(events, integrity)
    _write_table(flow, "sample_flow.csv")

    config_payload = {
        "seed": config.SEED,
        "caliper_sd": config.CALIPER_SD,
        "match_ratio": config.MATCH_RATIO,
        "sensitivity_caliper_sd": config.SENSITIVITY_CALIPER_SD,
        "sensitivity_ratio": config.SENSITIVITY_RATIO,
        "bootstrap": config.BOOTSTRAP,
        "permutations": config.PERMUTATIONS,
        "split_year": config.SPLIT_YEAR,
        "tau_r": config.TAU_R,
        "min_pre_months": config.MIN_PRE_MONTHS,
        "min_post_months": config.MIN_POST_MONTHS,
        "outcomes_primary": config.PRIMARY_OUTCOME,
        "outcomes_secondary": list(config.SECONDARY_OUTCOMES),
        "basins": list(config.BASINS),
        "coverage": config.COVERAGE,
        "no_imputation": True,
        "outcome_derived_predictors_excluded": True,
    }
    _save_json(config_payload, config.OUT / "models" / "config.json")

    summary = {
        "events_total": int(len(events)),
        "eligible": int(len(eligible)),
        "D1": int((eligible["D"] == 1).sum()),
        "D0": int((eligible["D"] == 0).sum()),
        "all3": int((eligible["all3_rec_time"] == 1).sum()),
        "matched": {k: {"pairs": int(len(v)), "unique_exposed_events": int(v["exposed_event_key"].nunique()) if len(v) else 0} for k, v in pairs_by_set.items()},
        "within_pairs": int(len(within_pairs)),
        "within_unique_grids": int(within_pairs["exposed_grid_key"].nunique()) if len(within_pairs) else 0,
        "between_pairs": int(len(between_pairs)),
        "between_unmatched": int(len(between_diag)),
        "temporal_train": int(events[(events["eligible"] == 1) & (events["year"] <= config.SPLIT_YEAR)].shape[0]),
        "temporal_test": int(events[(events["eligible"] == 1) & (events["year"] > config.SPLIT_YEAR)].shape[0]),
        "phase_space_events": int(len(ps)),
        "phase_space_gap_free": int(ps["complete_consecutive"].sum()) if not ps.empty else 0,
        "runtime_seconds": round(elapsed, 1),
        "software": {
            "python": __import__("sys").version.split()[0],
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
    }
    _save_json(summary, config.OUT / "models" / "summary.json")
    manifests.write_all()
    print(f"Done in {elapsed:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
