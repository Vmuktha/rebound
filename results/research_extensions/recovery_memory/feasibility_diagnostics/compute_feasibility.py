"""Reproducible feasibility diagnostics for the Recovery Memory extension.

This script is read-only with respect to every corrected baseline output. It
reads the immutable Layer 0/1 v2 and Stage 3 outputs and writes only inside
``results/research_extensions/recovery_memory/feasibility_diagnostics/``.

No imputation, matching estimate, hypothesis test or causal claim is produced
here. The tables quantify denominators, censoring, indicator coverage, common
support and validation-design feasibility so that Prompt 1 can make an
evidence-based go/no-go decision for Experiments A-D.
"""

from __future__ import annotations

import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
L1 = REPO / "results" / "corrected" / "layer1-v2-final"
S3 = REPO / "results" / "corrected" / "stage3-v2-final" / "stage3_grid_features.csv"
OUT = HERE

BASINS = [
    ("godavari", "godavari"),
    ("kaveri", "kaveri"),
    ("krishna", "krishna"),
    ("narmada", "narmada"),
    ("sabarmati", "sabarmati"),
    ("mahanadi", "mahanadi-pilot"),
]
INDICATORS = [("ndvi", "ndvi"), ("lst", "lst"), ("soil_moisture", "sm")]


def write(df: pd.DataFrame, name: str) -> None:
    df.to_csv(OUT / name, index=False)
    print(f"wrote {name}: {len(df)} rows")


def smd(a: pd.Series, b: pd.Series) -> float:
    a = a.dropna()
    b = b.dropna()
    if len(a) < 2 or len(b) < 2:
        return np.nan
    pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2.0)
    if pooled == 0:
        return np.nan
    return float((a.mean() - b.mean()) / pooled)


def overlap_coefficient(a: pd.Series, b: pd.Series, bins: int = 20) -> float:
    a = a.dropna().to_numpy()
    b = b.dropna().to_numpy()
    if len(a) == 0 or len(b) == 0:
        return np.nan
    lo = min(a.min(), b.min())
    hi = max(a.max(), b.max())
    if hi == lo:
        return 1.0
    edges = np.linspace(lo, hi, bins + 1)
    pa, _ = np.histogram(a, bins=edges, density=False)
    pb, _ = np.histogram(b, bins=edges, density=False)
    pa = pa / pa.sum()
    pb = pb / pb.sum()
    return float(np.minimum(pa, pb).sum())


def build_event_table() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for basin, dirn in BASINS:
        e = pd.read_csv(
            L1 / dirn / "recovery_event_summary.csv",
            parse_dates=[
                "stress_start_date",
                "stress_end_date",
                "recovery_window_start",
                "recovery_window_end",
            ],
        )
        nd = e[e.indicator == "ndvi"].copy()
        common = nd[
            [
                "basin",
                "grid_id",
                "event_id",
                "stress_start_date",
                "stress_end_date",
                "recovery_window_start",
                "recovery_window_end",
                "recovery_window_months",
                "event_status",
                "event_assessable",
                "has_stress_end",
                "has_recovery_window",
                "recovery_window_complete",
                "has_post_window_followup",
            ]
        ].copy()
        common["basin"] = basin
        for ind, short in INDICATORS:
            x = e[e.indicator == ind][
                [
                    "grid_id",
                    "event_id",
                    "recovery_achieved",
                    "recovery_failure",
                    "persistent_degradation",
                    "false_recovery",
                    "delayed_recovery_failure",
                    "max_rdi",
                    "recovery_failure_assessable",
                ]
            ].rename(
                columns={
                    c: f"{c}_{short}"
                    for c in [
                        "recovery_achieved",
                        "recovery_failure",
                        "persistent_degradation",
                        "false_recovery",
                        "delayed_recovery_failure",
                        "max_rdi",
                        "recovery_failure_assessable",
                    ]
                }
            )
            common = common.merge(x, on=["grid_id", "event_id"], how="left")
        common = common.sort_values(["grid_id", "event_id"]).reset_index(drop=True)
        common["prev_event_id"] = common.groupby("grid_id")["event_id"].shift(1)
        for c in [
            "event_assessable",
            "recovery_achieved_ndvi",
            "recovery_achieved_lst",
            "recovery_achieved_sm",
            "recovery_failure_ndvi",
            "persistent_degradation_ndvi",
            "max_rdi_ndvi",
            "recovery_window_end",
        ]:
            common["prev_" + c] = common.groupby("grid_id")[c].shift(1)
        common["next_event_id"] = common.groupby("grid_id")["event_id"].shift(-1)
        common["next_event_assessable"] = common.groupby("grid_id")[
            "event_assessable"
        ].shift(-1)
        common["gap_months"] = (
            common["stress_start_date"] - common["prev_recovery_window_end"]
        ).dt.days / 30.44
        common["stress_duration_months"] = (
            common["stress_end_date"] - common["stress_start_date"]
        ).dt.days / 30.44
        common["prior_known_pre"] = (
            (common["prev_event_assessable"] == 1)
            & (common["prev_recovery_window_end"] < common["stress_start_date"])
        ).astype(int)
        common["prior_deficit"] = np.where(
            common["prev_event_assessable"] == 1,
            1 - common["prev_recovery_achieved_ndvi"],
            np.nan,
        )
        frames.append(common)
    return pd.concat(frames, ignore_index=True)


def build_month_aggregates(ev: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    frames: list[pd.DataFrame] = []
    integrity: dict[str, float] = {
        "window_rows": 0,
        "window_rows_observed": 0,
        "window_rows_complete_triple": 0,
        "window_rows_with_srri": 0,
        "srri_max_abs_error": 0.0,
        "observed_rows": 0,
        "observed_rows_complete_triple": 0,
    }
    for basin, dirn in BASINS:
        g = pd.read_csv(
            L1 / dirn / "grid_month_recovery.csv",
            usecols=[
                "date",
                "grid_id",
                "event_id",
                "recovery_window",
                "months_since_stress_end",
                "observation_available",
                "ndvi",
                "lst",
                "soil_moisture",
                "rdi_ndvi",
                "rdi_lst",
                "rdi_soil_moisture",
                "srri",
                "recovery_achieved_ndvi",
                "recovery_achieved_lst",
                "recovery_achieved_soil_moisture",
                "stress_state",
            ],
            parse_dates=["date"],
            low_memory=False,
        )
        # Integrity checks on the complete panel.
        obs = g[g.observation_available == 1]
        w = g[g.recovery_window == 1]
        integrity["observed_rows"] += len(obs)
        integrity["observed_rows_complete_triple"] += int(
            (obs[["ndvi", "lst", "soil_moisture"]].notna().all(axis=1)).sum()
        )
        integrity["window_rows"] += len(w)
        integrity["window_rows_observed"] += int(
            (w.observation_available == 1).sum()
        )
        integrity["window_rows_complete_triple"] += int(
            (w[["ndvi", "lst", "soil_moisture"]].notna().all(axis=1)).sum()
        )
        integrity["window_rows_with_srri"] += int(w["srri"].notna().sum())
        if len(w):
            err = (
                w["srri"]
                - w[["rdi_ndvi", "rdi_lst", "rdi_soil_moisture"]].mean(axis=1)
            ).abs().max()
            integrity["srri_max_abs_error"] = max(
                integrity["srri_max_abs_error"], float(err) if pd.notna(err) else 0.0
            )
        g = g[g.event_id > 0].copy()
        bnd = ev.loc[
            ev.basin == basin,
            ["grid_id", "event_id", "stress_start_date", "recovery_window_end"],
        ]
        g = g.merge(bnd, on=["grid_id", "event_id"], how="left")
        g["win"] = g.recovery_window.fillna(0).astype(int)
        g["triple"] = (
            g.ndvi.notna() & g.lst.notna() & g.soil_moisture.notna()
        ).astype(int)
        g["win_obs"] = g.win * g.observation_available.fillna(0).astype(int)
        g["win_triple"] = g.win * g.triple
        g["win_srri"] = np.where(g.win == 1, g.srri, np.nan)
        ag = g.groupby(["grid_id", "event_id"]).agg(
            n_window=("win", "sum"),
            n_obs_window=("win_obs", "sum"),
            n_triple_window=("win_triple", "sum"),
            max_srri=("win_srri", "max"),
            mean_srri=("win_srri", "mean"),
            n_srri=("win_srri", "count"),
        )
        for ind, short in INDICATORS:
            c = f"recovery_achieved_{ind}"
            tmp = (
                g[(g.win == 1) & (g[c] == 1)]
                .groupby(["grid_id", "event_id"])
                ["months_since_stress_end"]
                .min()
                .rename(f"rec_time_{short}")
            )
            ag = ag.join(tmp, how="left")
        # Event stress severity from Layer 0 CSI.
        man = json.loads((L1 / dirn / "run_manifest.json").read_text())
        l0 = pd.read_csv(
            REPO / man["input_path"],
            usecols=["date", "grid_id", "CSI", "stress_state"],
            parse_dates=["date"],
            low_memory=False,
        )
        l0 = l0[l0.stress_state == 1][["date", "grid_id", "CSI"]]
        gg = g[["date", "grid_id", "event_id"]].merge(
            l0, on=["date", "grid_id"], how="left"
        )
        ag = ag.join(
            gg.groupby(["grid_id", "event_id"])["CSI"].max().rename("max_csi_stress"),
            how="left",
        )
        ag["basin"] = basin
        frames.append(ag.reset_index())

    month = pd.concat(frames, ignore_index=True)

    pre_rows: list[pd.DataFrame] = []
    for basin, dirn in BASINS:
        g = pd.read_csv(
            L1 / dirn / "grid_month_recovery.csv",
            usecols=[
                "date",
                "grid_id",
                "observation_available",
                "ndvi",
                "lst",
                "soil_moisture",
            ],
            parse_dates=["date"],
            low_memory=False,
        ).sort_values(["grid_id", "date"])
        g["obs"] = g.observation_available.fillna(0).astype(int)
        g["pre12_obs"] = g.groupby("grid_id", sort=False)["obs"].transform(
            lambda s: s.shift(1).rolling(12, min_periods=0).sum()
        )
        g["post6_obs"] = g.groupby("grid_id", sort=False)["obs"].transform(
            lambda s: s[::-1].rolling(6, min_periods=0).sum()[::-1].shift(-1)
        )
        bnd = ev.loc[
            ev.basin == basin,
            ["grid_id", "event_id", "stress_start_date", "recovery_window_end"],
        ].copy()
        bnd["date_pre"] = bnd.stress_start_date - pd.DateOffset(months=1)
        pre = g[["grid_id", "date", "pre12_obs"]].rename(
            columns={"date": "date_pre"}
        )
        post = g[["grid_id", "date", "post6_obs"]].rename(
            columns={"date": "recovery_window_end"}
        )
        r = (
            bnd.merge(pre, on=["grid_id", "date_pre"], how="left")
            .merge(post, on=["grid_id", "recovery_window_end"], how="left")
        )
        r["basin"] = basin
        pre_rows.append(
            r[["basin", "grid_id", "event_id", "pre12_obs", "post6_obs"]]
        )
    pre = pd.concat(pre_rows, ignore_index=True)
    return month, pre, integrity


def main() -> None:
    ev = build_event_table()
    month, pre, integrity = build_month_aggregates(ev)
    master = ev.merge(month, on=["basin", "grid_id", "event_id"], how="left")
    master = master.merge(pre, on=["basin", "grid_id", "event_id"], how="left")
    s3 = pd.read_csv(
        S3,
        usecols=[
            "basin",
            "grid_id",
            "lat",
            "lon",
            "coverage",
            "afri",
            "lambda_r",
            "srri",
            "failure_frequency",
            "stress_frequency",
            "true_recovery_duration",
            "cluster",
        ],
    ).rename(
        columns={
            "srri": "grid_srri_baseline",
            "failure_frequency": "grid_failure_frequency",
            "stress_frequency": "grid_stress_frequency",
            "true_recovery_duration": "grid_true_recovery_duration",
            "coverage": "grid_coverage",
        }
    )
    master = master.merge(s3, on=["basin", "grid_id"], how="left")
    master["year"] = master["stress_start_date"].dt.year
    master["month_start"] = master["stress_start_date"].dt.month
    rt = master[["rec_time_ndvi", "rec_time_lst", "rec_time_sm"]]
    master["rec_time_gap"] = rt.max(axis=1) - rt.min(axis=1)
    master["all3_rec_time"] = rt.notna().all(axis=1).astype(int)
    master["all3_recovered"] = (
        master[
            [
                "recovery_achieved_ndvi",
                "recovery_achieved_lst",
                "recovery_achieved_sm",
            ]
        ]
        == 1
    ).all(axis=1).astype(int)
    master["any_recovered"] = (
        master[
            [
                "recovery_achieved_ndvi",
                "recovery_achieved_lst",
                "recovery_achieved_sm",
            ]
        ]
        == 1
    ).any(axis=1).astype(int)
    master = master.sort_values(["basin", "grid_id", "event_id"]).reset_index(
        drop=True
    )
    for c in [
        "max_srri",
        "mean_srri",
        "rec_time_ndvi",
        "rec_time_lst",
        "rec_time_sm",
        "rec_time_gap",
    ]:
        master["prev_" + c] = master.groupby(["basin", "grid_id"])[c].shift(1)

    eligible = master[
        (master.prior_known_pre == 1) & (master.event_assessable == 1)
    ].copy()
    prior_known_all = master[master.prior_known_pre == 1].copy()
    pooled_rows = []

    # ------------------------------------------------------------------
    # 1. Sample-size waterfall
    # ------------------------------------------------------------------
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        if basin == "POOLED":
            d = master
            e = eligible
            pk = prior_known_all
            grids_s3 = int(len(s3[["basin", "grid_id"]].drop_duplicates()))
        else:
            d = master[master.basin == basin]
            e = eligible[eligible.basin == basin]
            pk = prior_known_all[prior_known_all.basin == basin]
            grids_s3 = int(s3[s3.basin == basin].grid_id.nunique())
        row = {
            "basin": basin,
            "grids_stage3": grids_s3,
            "grids_with_events": int(d.grid_id.nunique()),
            "grid_events": len(d),
            "assessable_events": int(d.event_assessable.sum()),
            "events_with_prior_event": int(d.prev_event_id.notna().sum()),
            "prior_known_pre": len(pk),
            "eligible_current_assessable": len(e),
            "inherited_deficit_D1": int(e.prior_deficit.sum()),
            "inherited_no_deficit_D0": int((e.prior_deficit == 0).sum()),
            "D_prevalence": float(e.prior_deficit.mean()) if len(e) else np.nan,
            "D_continuous_prior_max_srri_available": int(
                e.prev_max_srri.notna().sum()
            ),
            "current_incomplete_window": int(
                (pk.event_status == "incomplete_recovery_window").sum()
            ),
            "current_no_stress_end": int(
                (pk.event_status == "no_stress_end").sum()
            ),
            "current_no_recovery_window": int(
                (pk.event_status == "no_recovery_window").sum()
            ),
            "current_insufficient_followup": int(
                (pk.event_status == "insufficient_post_window_followup").sum()
            ),
            "censored_after_prior_known": int(len(pk) - pk.event_assessable.sum()),
        }
        rows.append(row)
        if basin == "POOLED":
            pooled_rows.append(row)
    waterfall = pd.DataFrame(rows)
    write(waterfall, "sample_size_waterfall.csv")

    # ------------------------------------------------------------------
    # 2. Event status / censoring
    # ------------------------------------------------------------------
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        if basin == "POOLED":
            d = master
            pk = prior_known_all
        else:
            d = master[master.basin == basin]
            pk = prior_known_all[prior_known_all.basin == basin]
        for subset, frame in [("all_events", d), ("prior_known", pk)]:
            vc = frame.event_status.value_counts(dropna=False)
            for status, n in vc.items():
                rows.append(
                    {
                        "basin": basin,
                        "subset": subset,
                        "event_status": status,
                        "n": int(n),
                        "pct": float(n / len(frame)) if len(frame) else np.nan,
                    }
                )
    write(pd.DataFrame(rows), "event_status_censoring.csv")

    # ------------------------------------------------------------------
    # 3. Indicator outcome availability
    # ------------------------------------------------------------------
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        e = eligible if basin == "POOLED" else eligible[eligible.basin == basin]
        for ind, short in INDICATORS:
            rows.append(
                {
                    "basin": basin,
                    "indicator": ind,
                    "eligible_events": len(e),
                    "recovered": int((e[f"recovery_achieved_{short}"] == 1).sum()),
                    "not_recovered": int((e[f"recovery_achieved_{short}"] == 0).sum()),
                    "recovery_time_available": int(e[f"rec_time_{short}"].notna().sum()),
                    "persistent_degradation_assessable": int(
                        (e[f"recovery_failure_assessable_{short}"] == 1).sum()
                    ),
                    "persistent_degradation": int(
                        e[f"persistent_degradation_{short}"].sum()
                    ),
                    "false_recovery": int(e[f"false_recovery_{short}"].sum()),
                    "delayed_recovery_failure": int(
                        e[f"delayed_recovery_failure_{short}"].sum()
                    ),
                    "recovery_failure": int(e[f"recovery_failure_{short}"].sum()),
                    "mean_max_rdi": float(e[f"max_rdi_{short}"].mean()),
                    "median_max_rdi": float(e[f"max_rdi_{short}"].median()),
                }
            )
    write(pd.DataFrame(rows), "indicator_outcomes.csv")

    # ------------------------------------------------------------------
    # 4. Experiment A matching support
    # ------------------------------------------------------------------
    eligible["S_z"] = eligible.groupby("basin")["max_csi_stress"].transform(
        lambda s: (s - s.mean()) / s.std()
    )

    def caliper_counts(d: pd.DataFrame) -> dict[str, np.ndarray]:
        out = {}
        for b, db in d.groupby("basin"):
            d1 = db[db.prior_deficit == 1]
            d0 = db[db.prior_deficit == 0]
            out[b] = np.array(
                [int(((d0.S_z - z).abs() <= 0.25).sum()) for z in d1.S_z.values]
            )
        return out

    def within_grid_caliper(d: pd.DataFrame) -> int:
        d1 = d[d.prior_deficit == 1]
        d0 = d[d.prior_deficit == 0]
        total = 0
        for (b, gid), dd in d1.groupby(["basin", "grid_id"]):
            d0g = d0[(d0.basin == b) & (d0.grid_id == gid)]
            z = dd.S_z.iloc[0]
            if len(d0g) and (((d0g.S_z - z).abs() <= 0.25).any()):
                total += len(dd)
        return total

    def both_level_blocks(d: pd.DataFrame) -> tuple[int, int, pd.DataFrame]:
        g = d.groupby(["basin", "grid_id"]).prior_deficit.agg(
            ["size", "sum", "nunique"]
        )
        both = g[g["nunique"] >= 2]
        keys = set(both.index)
        mask = pd.Series(
            [
                (b, gid) in keys
                for b, gid in zip(d.basin, d.grid_id)
            ],
            index=d.index,
        )
        return int(len(both)), int(mask.sum()), d[mask]

    basin_candidates = caliper_counts(eligible)
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        d = eligible if basin == "POOLED" else eligible[eligible.basin == basin].copy()
        d1 = d[d.prior_deficit == 1].copy()
        d0 = d[d.prior_deficit == 0].copy()
        if basin == "POOLED":
            cand_counts = np.concatenate(list(basin_candidates.values()))
            exact_support = np.nan
            exact_pct = np.nan
        else:
            cand_counts = basin_candidates[basin]
            dd = d.copy()
            dd["Sq"] = pd.qcut(
                dd.max_csi_stress, 5, labels=False, duplicates="drop"
            )
            dd["latq"] = pd.qcut(dd.lat, 5, labels=False, duplicates="drop")
            dd["lonq"] = pd.qcut(dd.lon, 5, labels=False, duplicates="drop")
            cell = (
                dd.groupby(["Sq", "latq", "lonq"], observed=True)
                .prior_deficit.agg(["size", "sum"])
                .reset_index()
            )
            cell["n0"] = cell["size"] - cell["sum"]
            d1c = dd[dd.prior_deficit == 1].merge(
                cell[["Sq", "latq", "lonq", "n0"]],
                on=["Sq", "latq", "lonq"],
                how="left",
            )
            exact_support = int((d1c.n0.fillna(0) > 0).sum())
            exact_pct = (
                float(exact_support / len(d1)) if len(d1) else np.nan
            )
        n_both, n_events_both, d_both = both_level_blocks(d)
        rows.append(
            {
                "basin": basin,
                "eligible": len(d),
                "D1": len(d1),
                "D0": len(d0),
                "completion_outcome_available": len(d),
                "time_outcome_available_ndvi": int(d.rec_time_ndvi.notna().sum()),
                "time_outcome_censored_ndvi": int(d.rec_time_ndvi.isna().sum()),
                "within_grid_both_levels": n_both,
                "within_grid_events_in_both_levels": n_events_both,
                "within_grid_D1_events": int((d_both.prior_deficit == 1).sum()),
                "within_grid_D1_within_caliper": within_grid_caliper(d),
                "between_grid_D1_with_caliper_candidate": int(
                    (cand_counts > 0).sum()
                ),
                "between_grid_caliper_pct": (
                    float((cand_counts > 0).mean()) if len(cand_counts) else np.nan
                ),
                "median_candidate_controls": (
                    float(np.median(cand_counts)) if len(cand_counts) else np.nan
                ),
                "exact_cell_D1_with_support": exact_support,
                "exact_cell_pct": exact_pct,
            }
        )
    write(pd.DataFrame(rows), "experiment_a_matching_support.csv")

    # ------------------------------------------------------------------
    # 5. Balance (pre-match SMD)
    # ------------------------------------------------------------------
    covariates = [
        "max_csi_stress",
        "stress_duration_months",
        "gap_months",
        "grid_srri_baseline",
        "afri",
        "lambda_r",
        "lat",
        "lon",
        "pre12_obs",
    ]
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        d = eligible if basin == "POOLED" else eligible[eligible.basin == basin]
        for cov in covariates:
            a = d.loc[d.prior_deficit == 1, cov]
            b = d.loc[d.prior_deficit == 0, cov]
            rows.append(
                {
                    "basin": basin,
                    "covariate": cov,
                    "mean_D1": float(a.mean()),
                    "mean_D0": float(b.mean()),
                    "smd": smd(a, b),
                    "n_D1": int(a.notna().sum()),
                    "n_D0": int(b.notna().sum()),
                    "note": (
                        "outcome-derived aggregate; not a clean pre-event covariate"
                        if cov in {"grid_srri_baseline", "afri", "lambda_r"}
                        else "structural or pre-event"
                    ),
                }
            )
    write(pd.DataFrame(rows), "balance_smd.csv")

    # ------------------------------------------------------------------
    # 6. Experiment B
    # ------------------------------------------------------------------
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        d = eligible if basin == "POOLED" else eligible[eligible.basin == basin]
        rec = d[d.all3_rec_time == 1]
        rows.append(
            {
                "basin": basin,
                "eligible": len(d),
                "all3_recovery_time": int((d.all3_rec_time == 1).sum()),
                "all3_recovered": int((d.all3_recovered == 1).sum()),
                "all3_recovery_time_and_recovered": int(
                    ((d.all3_rec_time == 1) & (d.all3_recovered == 1)).sum()
                ),
                "gap_mean": float(rec.rec_time_gap.mean()),
                "gap_median": float(rec.rec_time_gap.median()),
                "gap_sd": float(rec.rec_time_gap.std()),
                "gap_min": float(rec.rec_time_gap.min()),
                "gap_max": float(rec.rec_time_gap.max()),
                "gap_eq_0": int((rec.rec_time_gap == 0).sum()),
                "gap_eq_1": int((rec.rec_time_gap == 1).sum()),
                "gap_eq_2": int((rec.rec_time_gap == 2).sum()),
                "gap_eq_3": int((rec.rec_time_gap == 3).sum()),
                "gap_eq_4": int((rec.rec_time_gap == 4).sum()),
                "phase_space_candidates": int(
                    (
                        (d.all3_rec_time == 1)
                        & (d.pre12_obs >= 6)
                        & (d.post6_obs >= 3)
                    ).sum()
                ),
                "mean_triple_window_months": float(d.n_triple_window.mean()),
                "srri_available_events": int(d.max_srri.notna().sum()),
            }
        )
    write(pd.DataFrame(rows), "experiment_b_recovery_gap.csv")

    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        d = eligible if basin == "POOLED" else eligible[eligible.basin == basin]
        rec = d[d.all3_rec_time == 1]
        vc = rec.rec_time_gap.value_counts().sort_index()
        for gap, n in vc.items():
            rows.append(
                {
                    "basin": basin,
                    "recovery_time_gap_months": float(gap),
                    "n": int(n),
                    "pct_of_all3": float(n / len(rec)) if len(rec) else np.nan,
                }
            )
    write(pd.DataFrame(rows), "recovery_time_gap_distribution.csv")

    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        d = eligible if basin == "POOLED" else eligible[eligible.basin == basin]
        a = d.recovery_achieved_ndvi == 1
        b = d.recovery_achieved_lst == 1
        c = d.recovery_achieved_sm == 1
        patterns = {
            "all_recovered": a & b & c,
            "none_recovered": ~a & ~b & ~c,
            "ndvi_only": a & ~b & ~c,
            "lst_only": ~a & b & ~c,
            "sm_only": ~a & ~b & c,
            "ndvi_lst": a & b & ~c,
            "ndvi_sm": a & ~b & c,
            "lst_sm": ~a & b & c,
        }
        for name, mask in patterns.items():
            rows.append(
                {
                    "basin": basin,
                    "pattern": name,
                    "n": int(mask.sum()),
                    "pct": float(mask.mean()) if len(d) else np.nan,
                }
            )
    write(pd.DataFrame(rows), "indicator_discordance.csv")

    # ------------------------------------------------------------------
    # 7. Experiment C support
    # ------------------------------------------------------------------
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        d = eligible if basin == "POOLED" else eligible[eligible.basin == basin].copy()
        d1 = d[d.prior_deficit == 1]
        d0 = d[d.prior_deficit == 0]
        if basin == "POOLED":
            both_quintiles = np.nan
            events_in_both = np.nan
            d1_in_both = np.nan
        else:
            d["Sq"] = pd.qcut(d.max_csi_stress, 5, labels=False, duplicates="drop")
            q = d.groupby(["Sq", "prior_deficit"]).size().unstack(fill_value=0)
            if 0 not in q.columns:
                q[0] = 0
            if 1 not in q.columns:
                q[1] = 0
            both = q[(q[0] > 0) & (q[1] > 0)]
            both_quintiles = int(len(both))
            events_in_both = int(both.sum().sum())
            d1_in_both = int(both[1].sum())
        rows.append(
            {
                "basin": basin,
                "eligible": len(d),
                "D1": len(d1),
                "D0": len(d0),
                "S_mean_D1": float(d1.max_csi_stress.mean()),
                "S_sd_D1": float(d1.max_csi_stress.std()),
                "S_mean_D0": float(d0.max_csi_stress.mean()),
                "S_sd_D0": float(d0.max_csi_stress.std()),
                "S_min": float(d.max_csi_stress.min()),
                "S_max": float(d.max_csi_stress.max()),
                "S_overlap_coefficient": overlap_coefficient(
                    d1.max_csi_stress, d0.max_csi_stress
                ),
                "S_quintiles_with_both_levels": both_quintiles,
                "events_in_quintiles_with_both": events_in_both,
                "D1_in_quintiles_with_both": d1_in_both,
                "complete_case_S_D_outcome": int(
                    (
                        d.max_csi_stress.notna()
                        & d.prior_deficit.notna()
                        & d.recovery_achieved_ndvi.notna()
                    ).sum()
                ),
                "grid_baseline_covariate_available": int(
                    d.grid_srri_baseline.notna().sum()
                ),
            }
        )
    write(pd.DataFrame(rows), "experiment_c_support.csv")

    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        d = eligible if basin == "POOLED" else eligible[eligible.basin == basin]
        x = d.prev_max_srri.dropna()
        a = d.loc[d.prior_deficit == 1, "prev_max_srri"]
        b = d.loc[d.prior_deficit == 0, "prev_max_srri"]
        rows.append(
            {
                "basin": basin,
                "eligible": len(d),
                "D_continuous_prior_max_srri_available": int(len(x)),
                "mean": float(x.mean()) if len(x) else np.nan,
                "sd": float(x.std()) if len(x) else np.nan,
                "p25": float(x.quantile(0.25)) if len(x) else np.nan,
                "median": float(x.median()) if len(x) else np.nan,
                "p75": float(x.quantile(0.75)) if len(x) else np.nan,
                "max": float(x.max()) if len(x) else np.nan,
                "mean_prior_max_srri_D1": float(a.mean()) if len(a) else np.nan,
                "mean_prior_max_srri_D0": float(b.mean()) if len(b) else np.nan,
                "smd_prior_max_srri": smd(a, b),
            }
        )
    write(pd.DataFrame(rows), "continuous_exposure_support.csv")

    # ------------------------------------------------------------------
    # 6b. Exposure-definition sensitivity (all based on the prior event)
    # ------------------------------------------------------------------
    eligible["prev_all3_recovered"] = (
        eligible[
            [
                "prev_recovery_achieved_ndvi",
                "prev_recovery_achieved_lst",
                "prev_recovery_achieved_sm",
            ]
        ]
        == 1
    ).all(axis=1).astype(int)
    eligible["prev_none_recovered"] = (
        eligible[
            [
                "prev_recovery_achieved_ndvi",
                "prev_recovery_achieved_lst",
                "prev_recovery_achieved_sm",
            ]
        ]
        == 0
    ).all(axis=1).astype(int)
    slow_valid = eligible["prev_rec_time_ndvi"].notna()
    eligible["prev_ndvi_slow"] = np.where(
        slow_valid,
        (eligible["prev_rec_time_ndvi"] >= 4).astype(float),
        np.nan,
    )
    exposure_defs = {
        "prior_ndvi_nonrecovery": (
            eligible["prior_deficit"] == 1,
            eligible["prior_deficit"].notna(),
        ),
        "prior_all3_nonrecovery": (
            eligible["prev_all3_recovered"] == 0,
            eligible["prev_all3_recovered"].notna(),
        ),
        "prior_none_recovered": (
            eligible["prev_none_recovered"] == 1,
            eligible["prev_none_recovered"].notna(),
        ),
        "prior_ndvi_persistent_degradation": (
            eligible["prev_persistent_degradation_ndvi"] == 1,
            eligible["prev_persistent_degradation_ndvi"].notna(),
        ),
        "prior_ndvi_slow_recovery_ge4m": (
            eligible["prev_ndvi_slow"] == 1,
            slow_valid,
        ),
        "prior_max_srri_above_median": (
            eligible["prev_max_srri"] > eligible["prev_max_srri"].median(),
            eligible["prev_max_srri"].notna(),
        ),
    }
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        base = eligible if basin == "POOLED" else eligible[eligible.basin == basin]
        for name, (mask, valid) in exposure_defs.items():
            d = base[valid.loc[base.index]]
            m = mask.loc[d.index]
            d1 = d[m]
            d0 = d[~m]
            y1 = 1 - d1["recovery_achieved_ndvi"].mean()
            y0 = 1 - d0["recovery_achieved_ndvi"].mean()
            rows.append(
                {
                    "basin": basin,
                    "exposure_definition": name,
                    "n_valid": len(d),
                    "n_D1": len(d1),
                    "n_D0": len(d0),
                    "prevalence": float(len(d1) / len(d)) if len(d) else np.nan,
                    "ndvi_non_recovery_D1": float(y1),
                    "ndvi_non_recovery_D0": float(y0),
                    "ndvi_risk_difference": float(y1 - y0),
                    "note": "descriptive feasibility contrast; not an inferential result",
                }
            )
    write(pd.DataFrame(rows), "exposure_definition_sensitivity.csv")

    rows = []
    for basin, dirn in BASINS:
        d = eligible[eligible.basin == basin].copy()
        d["Sq"] = pd.qcut(d.max_csi_stress, 5, labels=False, duplicates="drop")
        for sq, g in d.groupby("Sq", observed=True):
            rows.append(
                {
                    "basin": basin,
                    "S_quintile": int(sq),
                    "S_min": float(g.max_csi_stress.min()),
                    "S_max": float(g.max_csi_stress.max()),
                    "n_total": len(g),
                    "n_D0": int((g.prior_deficit == 0).sum()),
                    "n_D1": int((g.prior_deficit == 1).sum()),
                    "D_rate": float(g.prior_deficit.mean()),
                }
            )
    write(pd.DataFrame(rows), "severity_support_grid.csv")

    # ------------------------------------------------------------------
    # 8. Experiment D validation design
    # ------------------------------------------------------------------
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        d = eligible if basin == "POOLED" else eligible[eligible.basin == basin]
        train = d[d.year <= 2012]
        test = d[d.year > 2012]
        rows.append(
            {
                "basin": basin,
                "eligible": len(d),
                "train_le_2012": len(train),
                "test_gt_2012": len(test),
                "D1_train": int(train.prior_deficit.sum()),
                "D1_test": int(test.prior_deficit.sum()),
                "lolo_test_n": len(d),
                "lolo_train_n": (
                    len(eligible) - len(d) if basin != "POOLED" else np.nan
                ),
                "events_with_next_assessable_event": int(
                    (d.next_event_assessable == 1).sum()
                ),
                "min_year": int(d.year.min()),
                "max_year": int(d.year.max()),
                "n_years": int(d.year.nunique()),
                "negative_control_permutation_feasible": bool(
                    len(d) >= 100 and d.prior_deficit.nunique() == 2
                ),
                "negative_control_future_state_feasible": bool(
                    (d.next_event_assessable == 1).sum() >= 100
                ),
            }
        )
    write(pd.DataFrame(rows), "experiment_d_validation_design.csv")

    rows = []
    for basin, dirn in BASINS:
        d = master[master.basin == basin]
        e = eligible[eligible.basin == basin]
        for year in sorted(d.year.dropna().unique()):
            rows.append(
                {
                    "basin": basin,
                    "year": int(year),
                    "grid_events": int((d.year == year).sum()),
                    "assessable_events": int(
                        ((d.year == year) & (d.event_assessable == 1)).sum()
                    ),
                    "eligible_events": int((e.year == year).sum()),
                    "eligible_D1": int(
                        ((e.year == year) & (e.prior_deficit == 1)).sum()
                    ),
                }
            )
    write(pd.DataFrame(rows), "temporal_counts.csv")

    # ------------------------------------------------------------------
    # 9. Data-integrity checks
    # ------------------------------------------------------------------
    long_event = []
    for basin, dirn in BASINS:
        part = pd.read_csv(
            L1 / dirn / "recovery_event_summary.csv",
            usecols=[
                "grid_id",
                "event_id",
                "indicator",
                "stress_start_date",
                "stress_end_date",
                "recovery_window_start",
                "recovery_window_end",
            ],
        )
        part["basin"] = basin
        long_event.append(part)
    long_event = pd.concat(long_event, ignore_index=True)
    for c in [
        "stress_start_date",
        "stress_end_date",
        "recovery_window_start",
        "recovery_window_end",
    ]:
        long_event[c] = long_event[c].fillna("MISSING")
    per_event = long_event.groupby(["basin", "grid_id", "event_id"]).agg(
        indicators=("indicator", "nunique"),
        starts=("stress_start_date", "nunique"),
        ends=("stress_end_date", "nunique"),
        wstarts=("recovery_window_start", "nunique"),
        wends=("recovery_window_end", "nunique"),
    )
    mono = (
        master.sort_values(["basin", "grid_id", "event_id"])
        .groupby(["basin", "grid_id"])["stress_start_date"]
        .apply(lambda s: s.is_monotonic_increasing)
        .mean()
    )
    rt_range = pd.concat(
        [eligible[f"rec_time_{s}"] for _, s in INDICATORS]
    ).dropna()
    rec_time_consistency = []
    for ind, short in INDICATORS:
        rec_time_consistency.append(
            int(
                (
                    eligible[f"rec_time_{short}"].notna()
                    != (eligible[f"recovery_achieved_{short}"] == 1)
                ).sum()
            )
        )
    checks = [
        (
            "grid_event_keys_unique",
            int(master.duplicated(["basin", "grid_id", "event_id"]).sum()),
            0,
            "master event table",
        ),
        (
            "indicator_rows_per_event_all_3",
            float((per_event.indicators == 3).mean()),
            1.0,
            "event summary long format",
        ),
        (
            "stress_start_identical_across_indicators",
            float((per_event.starts == 1).mean()),
            1.0,
            "event summary long format",
        ),
        (
            "stress_end_identical_across_indicators",
            float((per_event.ends == 1).mean()),
            1.0,
            "event summary long format",
        ),
        (
            "recovery_window_identical_across_indicators",
            float(((per_event.wstarts == 1) & (per_event.wends == 1)).mean()),
            1.0,
            "event summary long format",
        ),
        (
            "stress_start_monotonic_by_event_id",
            float(mono),
            1.0,
            "per basin/grid",
        ),
        (
            "prior_window_end_before_current_start",
            float(
                (
                    eligible.prev_recovery_window_end
                    < eligible.stress_start_date
                ).mean()
            ),
            1.0,
            "eligible events",
        ),
        (
            "observation_available_implies_complete_triple",
            float(
                integrity["observed_rows_complete_triple"]
                / integrity["observed_rows"]
            ),
            1.0,
            "complete grid-month panel",
        ),
        (
            "recovery_window_rows_observed",
            float(
                integrity["window_rows_observed"] / integrity["window_rows"]
            ),
            1.0,
            "complete grid-month panel",
        ),
        (
            "recovery_window_rows_complete_triple",
            float(
                integrity["window_rows_complete_triple"]
                / integrity["window_rows"]
            ),
            1.0,
            "complete grid-month panel",
        ),
        (
            "srri_available_in_window",
            float(integrity["window_rows_with_srri"] / integrity["window_rows"]),
            0.99,
            "complete grid-month panel",
        ),
        (
            "srri_equals_mean_rdi_max_abs_error",
            float(integrity["srri_max_abs_error"]),
            0.0,
            "complete grid-month panel",
        ),
        (
            "recovery_time_within_2_to_6_months",
            float(((rt_range >= 2) & (rt_range <= 6)).mean()),
            1.0,
            "events with a recovery time",
        ),
        (
            "recovery_time_matches_recovery_achieved_mismatches",
            int(sum(rec_time_consistency)),
            0,
            "sum over three indicators",
        ),
        (
            "eligible_events_with_D_known",
            float(eligible.prior_deficit.notna().mean()),
            1.0,
            "eligible events",
        ),
        (
            "eligible_events_with_severity_known",
            float(eligible.max_csi_stress.notna().mean()),
            1.0,
            "eligible events",
        ),
        (
            "stage3_covariate_merge_coverage",
            float(eligible.grid_srri_baseline.notna().mean()),
            1.0,
            "eligible events",
        ),
    ]
    out_checks = []
    notes = {
        "stress_end_identical_across_indicators": "all-missing values encoded as MISSING; events without a stress end are consistent across indicators",
        "recovery_window_identical_across_indicators": "all-missing values encoded as MISSING; events without a window are consistent across indicators",
        "srri_available_in_window": "missing RRM baseline propagates to NaN by policy; 0.99 is a data-quality gate, not a claim of complete SRRI",
        "recovery_window_rows_complete_triple": "complete-case panel: an observed month carries all three indicators",
    }
    for check, value, expected, scope in checks:
        if check in {
            "grid_event_keys_unique",
            "recovery_time_matches_recovery_achieved_mismatches",
        }:
            ok = value == expected
        elif check == "srri_available_in_window":
            ok = value >= expected
        else:
            ok = (
                abs(value - expected) <= 1e-9
                if isinstance(value, float)
                else value == expected
            )
        out_checks.append(
            {
                "check": check,
                "value": value,
                "expected": expected,
                "status": "pass" if ok else "review",
                "scope": scope,
                "note": notes.get(check, ""),
            }
        )
    write(pd.DataFrame(out_checks), "data_integrity_checks.csv")

    # ------------------------------------------------------------------
    # 9b. Descriptive crude outcome contrasts (no inference, no p-values)
    # ------------------------------------------------------------------
    rows = []
    for basin, dirn in BASINS + [("POOLED", None)]:
        d = eligible if basin == "POOLED" else eligible[eligible.basin == basin]
        for ind, short in INDICATORS:
            d1 = d[d.prior_deficit == 1]
            d0 = d[d.prior_deficit == 0]
            y1 = d1[f"recovery_achieved_{short}"]
            y0 = d0[f"recovery_achieved_{short}"]
            p1 = 1 - y1.mean()
            p0 = 1 - y0.mean()
            rows.append(
                {
                    "basin": basin,
                    "indicator": ind,
                    "outcome": "non_recovery",
                    "n_D1": len(d1),
                    "n_D0": len(d0),
                    "rate_D1": float(p1),
                    "rate_D0": float(p0),
                    "risk_difference": float(p1 - p0),
                    "risk_ratio": float(p1 / p0) if p0 else np.nan,
                    "note": "descriptive crude contrast; not an inferential or causal estimate",
                }
            )
    write(pd.DataFrame(rows), "descriptive_outcomes_by_D.csv")

    # ------------------------------------------------------------------
    # 9c. Simple detectability arithmetic (design diagnostic only)
    # ------------------------------------------------------------------
    z = 1.959963984540054 + 0.8416212335729143  # alpha .05 two-sided, power .80
    rows = []
    n1 = int(eligible.prior_deficit.sum())
    n0 = int((eligible.prior_deficit == 0).sum())
    n1_self = int(
        pd.read_csv(OUT / "experiment_a_matching_support.csv")
        .query("basin != 'POOLED'")
        .within_grid_D1_within_caliper.sum()
    )
    for ind, short in INDICATORS:
        p = float(1 - eligible[f"recovery_achieved_{short}"].mean())
        mdd = z * np.sqrt(p * (1 - p) * (1 / n1 + 1 / n0))
        mdd_self = z * np.sqrt(p * (1 - p) * (1 / n1_self + 1 / n1_self))
        rows.append(
            {
                "design": "between_grid_pooled",
                "indicator": ind,
                "n_exposed": n1,
                "n_unexposed": n0,
                "baseline_non_recovery_rate": p,
                "mdd_two_sided_alpha_0.05_power_0.80": float(mdd),
                "note": "two-proportion arithmetic; ignores clustering, matching and multiplicity",
            }
        )
        rows.append(
            {
                "design": "within_grid_caliper_1to1",
                "indicator": ind,
                "n_exposed": n1_self,
                "n_unexposed": n1_self,
                "baseline_non_recovery_rate": p,
                "mdd_two_sided_alpha_0.05_power_0.80": float(mdd_self),
                "note": "approximate 1:1 paired size; ignores within-grid correlation",
            }
        )
    write(pd.DataFrame(rows), "detectability_mdd.csv")

    # ------------------------------------------------------------------
    # 10. Key numbers for the report
    # ------------------------------------------------------------------
    key = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "platform": platform.platform(),
        "total_grid_events": int(len(master)),
        "total_assessable_events": int(master.event_assessable.sum()),
        "total_prior_known_events": int(master.prior_known_pre.sum()),
        "eligible_events": int(len(eligible)),
        "eligible_D1": int(eligible.prior_deficit.sum()),
        "eligible_D0": int((eligible.prior_deficit == 0).sum()),
        "D_prevalence": float(eligible.prior_deficit.mean()),
        "D_continuous_prior_max_srri_available": int(
            eligible.prev_max_srri.notna().sum()
        ),
        "all3_recovery_time_events": int((eligible.all3_rec_time == 1).sum()),
        "phase_space_candidates": int(
            (
                (eligible.all3_rec_time == 1)
                & (eligible.pre12_obs >= 6)
                & (eligible.post6_obs >= 3)
            ).sum()
        ),
        "within_grid_both_level_blocks": int(
            (
                eligible.groupby(["basin", "grid_id"]).prior_deficit.nunique()
                >= 2
            ).sum()
        ),
        "between_grid_caliper_supported_D1": int(
            pd.read_csv(OUT / "experiment_a_matching_support.csv")
            .query("basin != 'POOLED'")
            .between_grid_D1_with_caliper_candidate.sum()
        ),
        "temporal_train_2012": int((eligible.year <= 2012).sum()),
        "temporal_test_2012": int((eligible.year > 2012).sum()),
        "basins": int(master.basin.nunique()),
        "observation_period": [
            str(master.stress_start_date.min().date()),
            str(master.stress_start_date.max().date()),
        ],
        "integrity_review_count": int(
            (pd.DataFrame(out_checks).status == "review").sum()
        ),
    }
    (OUT / "key_numbers.json").write_text(json.dumps(key, indent=2))
    print("wrote key_numbers.json")


if __name__ == "__main__":
    main()
