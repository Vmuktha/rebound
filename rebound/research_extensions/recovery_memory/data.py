"""Event-history reconstruction and analysis-ready datasets.

The definitions here reproduce the authoritative feasibility package exactly
(see ``analysis_specification.md`` and ``data_dictionary.md``):

* event unit = ``(basin, grid_id, event_id)``;
* inherited state is known only when the immediately preceding event is
  assessable and its recovery-window end is strictly before the current
  stress start;
* ``D = 1`` means the preceding event did not achieve NDVI recovery;
* unknown inherited states are retained, never forced into D=0/D=1.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import config


EVENT_COLUMNS = [
    "basin",
    "grid_id",
    "indicator",
    "event_id",
    "stress_start_date",
    "stress_end_date",
    "recovery_window_start",
    "recovery_window_end",
    "recovery_window_months",
    "recovery_achieved",
    "persistent_degradation",
    "false_recovery",
    "delayed_recovery_failure",
    "recovery_failure",
    "max_rdi",
    "event_status",
    "event_assessable",
    "has_stress_end",
    "has_recovery_window",
    "recovery_window_complete",
    "has_post_window_followup",
    "persistent_degradation_assessable",
    "false_recovery_assessable",
]

GM_COLUMNS = [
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
    "rrm_median_ndvi",
    "rrm_low_ndvi",
    "rrm_high_ndvi",
    "rrm_median_lst",
    "rrm_low_lst",
    "rrm_high_lst",
    "rrm_median_soil_moisture",
    "rrm_low_soil_moisture",
    "rrm_high_soil_moisture",
]


@dataclass
class BasinData:
    events: pd.DataFrame
    trajectories: pd.DataFrame
    integrity: dict


def _wide_events(basin: str) -> pd.DataFrame:
    path = config.L1 / config.basin_dir(basin) / "recovery_event_summary.csv"
    raw = pd.read_csv(
        path,
        usecols=EVENT_COLUMNS,
        parse_dates=[
            "stress_start_date",
            "stress_end_date",
            "recovery_window_start",
            "recovery_window_end",
        ],
    )
    nd = raw[raw.indicator == "ndvi"].copy()
    keep = [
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
    wide = nd[keep].copy()
    for ind, short in config.INDICATORS:
        piece = raw[raw.indicator == ind][
            [
                "grid_id",
                "event_id",
                "recovery_achieved",
                "persistent_degradation",
                "false_recovery",
                "delayed_recovery_failure",
                "recovery_failure",
                "max_rdi",
                "persistent_degradation_assessable",
                "false_recovery_assessable",
            ]
        ].rename(
            columns={
                "recovery_achieved": f"recovery_achieved_{short}",
                "persistent_degradation": f"persistent_degradation_{short}",
                "false_recovery": f"false_recovery_{short}",
                "delayed_recovery_failure": f"delayed_recovery_failure_{short}",
                "recovery_failure": f"recovery_failure_{short}",
                "max_rdi": f"max_rdi_{short}",
                "persistent_degradation_assessable": f"persistent_degradation_assessable_{short}",
                "false_recovery_assessable": f"false_recovery_assessable_{short}",
            }
        )
        wide = wide.merge(piece, on=["grid_id", "event_id"], how="left", validate="one_to_one")
    wide.insert(0, "basin", basin)
    wide["grid_key"] = basin + "|" + wide["grid_id"].astype(str)
    wide["event_key"] = wide["grid_key"] + "|" + wide["event_id"].astype(str)
    return wide.sort_values(["grid_id", "event_id"]).reset_index(drop=True)


def _month_rel(dates: pd.Series, starts: pd.Series) -> pd.Series:
    return (dates.dt.year - starts.dt.year) * 12 + (dates.dt.month - starts.dt.month)


def _basin_months(basin: str, events: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return event aggregates, pre/post coverage and the grid-month panel."""
    path = config.L1 / config.basin_dir(basin) / "grid_month_recovery.csv"
    gm = pd.read_csv(path, usecols=GM_COLUMNS, parse_dates=["date"], low_memory=False)
    gm = gm.sort_values("date").reset_index(drop=True)

    # --- event aggregates from the six-month recovery window ---
    win = gm[gm.recovery_window == 1].copy()
    win["srri_win"] = win["srri"]
    agg = win.groupby(["grid_id", "event_id"]).agg(
        n_window=("recovery_window", "sum"),
        n_obs_window=("observation_available", "sum"),
        n_srri=("srri_win", "count"),
        max_srri=("srri_win", "max"),
        mean_srri=("srri_win", "mean"),
    )
    for ind, short in config.INDICATORS:
        col = f"recovery_achieved_{ind}"
        rec = (
            win[(win[col] == 1) & win["months_since_stress_end"].notna()]
            .groupby(["grid_id", "event_id"])["months_since_stress_end"]
            .min()
            .rename(f"rec_time_{short}")
        )
        agg = agg.join(rec, how="left")
    agg = agg.reset_index().merge(
        events[["grid_id", "event_id"]], on=["grid_id", "event_id"], how="right"
    )
    agg["event_key"] = basin + "|" + agg["grid_id"].astype(str) + "|" + agg["event_id"].astype(str)

    # --- pre-event and post-window observation coverage (full 240-month panel) ---
    gm["obs"] = gm["observation_available"].fillna(0).astype(int)
    gm["pre12_obs_map"] = gm.groupby("grid_id", sort=False)["obs"].transform(
        lambda s: s.shift(1).rolling(12, min_periods=0).sum()
    )
    gm["post6_obs_map"] = gm.groupby("grid_id", sort=False)["obs"].transform(
        lambda s: s[::-1].rolling(6, min_periods=0).sum()[::-1].shift(-1)
    )
    bnd = events[
        ["grid_id", "event_id", "stress_start_date", "stress_end_date", "recovery_window_end"]
    ].copy()
    bnd["date_pre"] = bnd["stress_start_date"] - pd.DateOffset(months=1)
    pre = gm[["grid_id", "date", "pre12_obs_map"]].rename(columns={"date": "date_pre"})
    post = gm[["grid_id", "date", "post6_obs_map"]].rename(columns={"date": "recovery_window_end"})
    coverage = (
        bnd.merge(pre, on=["grid_id", "date_pre"], how="left")
        .merge(post, on=["grid_id", "recovery_window_end"], how="left")
        .rename(columns={"pre12_obs_map": "pre12_obs", "post6_obs_map": "post6_obs"})
        [["grid_id", "event_id", "pre12_obs", "post6_obs"]]
    )

    # The per-event trajectories are constructed from the full grid-month panel
    # after eligibility is known, so overlapping events in the same grid each
    # receive their own complete 12-month pre / 6-month post window. A single
    # grid-month may therefore contribute to more than one event trajectory.
    return agg, coverage, gm


def _build_trajectories(
    basin: str, events: pd.DataFrame, gm: pd.DataFrame, eligible_mask: pd.Series
) -> pd.DataFrame:
    """Build real per-event monthly trajectories for eligible events only.

    Window membership is event-specific: 12 months before the stress start
    through 6 months after the recovery-window end. Overlap between successive
    events is allowed and documented; months are never fabricated.
    """
    el = events.loc[
        eligible_mask,
        [
            "grid_id",
            "event_id",
            "event_key",
            "stress_start_date",
            "stress_end_date",
            "recovery_window_end",
        ],
    ].copy()
    if el.empty:
        return pd.DataFrame()
    panel = gm.drop(columns=["event_id", "months_since_stress_end"], errors="ignore")
    traj = panel.merge(el, on="grid_id", how="inner")
    traj["stress_duration_months"] = (
        (traj["stress_end_date"] - traj["stress_start_date"]).dt.days / 30.44
    )
    traj["rel_month"] = _month_rel(traj["date"], traj["stress_start_date"])
    end_rel = _month_rel(traj["recovery_window_end"], traj["stress_start_date"])
    keep = pd.Series(False, index=traj.index)
    # Keep the pre-event 12 months and the window/post-window span.
    keep |= traj["rel_month"].between(-12, -1)
    keep |= traj["rel_month"].between(0, end_rel + 6)
    traj = traj[keep].copy()
    traj["phase"] = np.select(
        [
            traj["rel_month"] < 0,
            traj["recovery_window"] == 1,
            traj["rel_month"] <= traj["stress_duration_months"],
        ],
        ["pre", "recovery_window", "stress"],
        default="post",
    )
    traj["observed"] = traj["observation_available"].fillna(0).astype(int)
    traj = traj.rename(columns={"rdi_soil_moisture": "rdi_sm"})
    traj["grid_key"] = basin + "|" + traj["grid_id"].astype(str)
    traj["event_key"] = (
        basin
        + "|"
        + traj["grid_id"].astype(str)
        + "|"
        + traj["event_id"].astype(str)
    )
    traj["basin"] = basin
    traj["is_eligible"] = 1
    return traj



def _layer0_features(basin: str, events: pd.DataFrame, integrity: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Current-event severity, pre-event aligned means, and rainfall trajectories."""
    path = config.layer0_path(basin)
    l0 = pd.read_csv(
        path,
        usecols=[
            "date",
            "grid_id",
            "rainfall",
            "CSI",
            "stress_state",
            "z_ndvi_aligned",
            "z_lst_aligned",
            "z_soil_moisture_aligned",
        ],
        parse_dates=["date"],
        low_memory=False,
    ).sort_values(["grid_id", "date"])

    for col, out in [
        ("z_ndvi_aligned", "pre_ndvi_aligned"),
        ("z_lst_aligned", "pre_lst_aligned"),
        ("z_soil_moisture_aligned", "pre_sm_aligned"),
    ]:
        l0[out] = l0.groupby("grid_id", sort=False)[col].transform(
            lambda s: s.shift(1).rolling(12, min_periods=6).mean()
        )

    bnd = events[["grid_id", "event_id", "stress_start_date"]].copy()
    bnd["date_pre"] = bnd["stress_start_date"] - pd.DateOffset(months=1)
    pre = l0[["grid_id", "date", "pre_ndvi_aligned", "pre_lst_aligned", "pre_sm_aligned"]].rename(
        columns={"date": "date_pre"}
    )
    pre_feat = bnd.merge(pre, on=["grid_id", "date_pre"], how="left")[
        ["grid_id", "event_id", "pre_ndvi_aligned", "pre_lst_aligned", "pre_sm_aligned"]
    ]

    stress = l0[l0.stress_state == 1][["date", "grid_id", "CSI"]].sort_values("date")
    ev_sorted = events.sort_values("stress_start_date")
    pair = pd.merge_asof(
        stress,
        ev_sorted[["grid_id", "event_id", "stress_start_date", "stress_end_date"]],
        left_on="date",
        right_on="stress_start_date",
        by="grid_id",
        direction="backward",
        allow_exact_matches=True,
    )
    pair = pair[pair["date"] <= pair["stress_end_date"]]
    severity = pair.groupby(["grid_id", "event_id"])["CSI"].max().rename("max_csi_stress").reset_index()
    rain = l0[["date", "grid_id", "rainfall"]]
    integrity["events_with_severity"] = int(severity.shape[0])
    return pre_feat, severity, rain


def build_basin(basin: str) -> BasinData:
    integrity: dict = {}
    events = _wide_events(basin)
    agg, coverage, gm = _basin_months(basin, events)
    pre_feat, severity, rain = _layer0_features(basin, events, integrity)

    events = (
        events.merge(agg.drop(columns=["grid_id", "event_id"]), on="event_key", how="left")
        .merge(coverage, on=["grid_id", "event_id"], how="left")
        .merge(pre_feat, on=["grid_id", "event_id"], how="left")
        .merge(severity, on=["grid_id", "event_id"], how="left")
    )
    events["year"] = events["stress_start_date"].dt.year
    events["month_start"] = events["stress_start_date"].dt.month
    events["stress_duration_months"] = (
        (events["stress_end_date"] - events["stress_start_date"]).dt.days / 30.44
    )
    for short in config.SHORT:
        events[f"persistent_degradation_{short}"] = events[
            f"persistent_degradation_{short}"
        ].where(events[f"persistent_degradation_assessable_{short}"] == 1)
        events[f"false_recovery_{short}"] = events[f"false_recovery_{short}"].where(
            events[f"false_recovery_assessable_{short}"] == 1
        )
    events["rec_time_gap"] = (
        events[["rec_time_ndvi", "rec_time_lst", "rec_time_sm"]].max(axis=1)
        - events[["rec_time_ndvi", "rec_time_lst", "rec_time_sm"]].min(axis=1)
    )
    events["all3_rec_time"] = events[["rec_time_ndvi", "rec_time_lst", "rec_time_sm"]].notna().all(axis=1).astype(int)
    events["all3_recovered"] = (
        events[["recovery_achieved_ndvi", "recovery_achieved_lst", "recovery_achieved_sm"]] == 1
    ).all(axis=1).astype(int)
    events["any_recovered"] = (
        events[["recovery_achieved_ndvi", "recovery_achieved_lst", "recovery_achieved_sm"]] == 1
    ).any(axis=1).astype(int)

    events = events.sort_values(["grid_key", "event_id", "stress_start_date"]).reset_index(drop=True)
    group = events.groupby("grid_key", sort=False)
    events["prev_event_id"] = group["event_id"].shift(1)
    events["prev_event_key"] = group["event_key"].shift(1)
    events["prev2_event_id"] = group["event_id"].shift(2)
    events["prev2_event_key"] = group["event_key"].shift(2)
    for col in [
        "event_assessable",
        "recovery_achieved_ndvi",
        "recovery_achieved_lst",
        "recovery_achieved_sm",
        "persistent_degradation_ndvi",
        "all3_recovered",
        "recovery_window_end",
        "stress_start_date",
        "max_srri",
        "max_rdi_ndvi",
        "max_csi_stress",
        "rec_time_ndvi",
    ]:
        events["prev_" + col] = group[col].shift(1)
        events["prev2_" + col] = group[col].shift(2)
    events["gap_months"] = (
        (events["stress_start_date"] - events["prev_recovery_window_end"]).dt.days / 30.44
    )

    events["prior_known_pre"] = (
        events["prev_event_id"].notna()
        & (events["prev_event_assessable"] == 1)
        & (events["prev_recovery_window_end"] < events["stress_start_date"])
    ).astype(int)
    events["inherited_state"] = np.select(
        [
            events["prior_known_pre"] == 0,
            events["prev_recovery_achieved_ndvi"] == 1,
            events["prev_recovery_achieved_ndvi"] == 0,
        ],
        ["unknown", "recovered", "unresolved"],
        default="unknown",
    )
    events["D"] = np.where(events["prior_known_pre"] == 1, (events["inherited_state"] == "unresolved").astype(float), np.nan)
    events["eligible"] = ((events["event_assessable"] == 1) & (events["prior_known_pre"] == 1)).astype(int)
    events["prior_max_srri"] = events["prev_max_srri"]
    events["prior_max_rdi_ndvi"] = events["prev_max_rdi_ndvi"]

    events["prior2_known"] = (
        events["prev2_event_id"].notna()
        & (events["prev2_event_assessable"] == 1)
        & (events["prev2_recovery_window_end"] < events["stress_start_date"])
    ).astype(int)
    events["prior2_unresolved"] = np.where(
        events["prior2_known"] == 1,
        (events["prev2_recovery_achieved_ndvi"] == 0).astype(float),
        np.nan,
    )

    eligible_mask = events["eligible"] == 1
    mu = events.loc[eligible_mask, "max_csi_stress"].mean()
    sd = events.loc[eligible_mask, "max_csi_stress"].std(ddof=1)
    events["S_z"] = (events["max_csi_stress"] - mu) / sd if sd and np.isfinite(sd) else np.nan
    events["S_center"] = mu
    events["S_sd"] = sd

    nxt = events.groupby("grid_key", sort=False)
    events["next_event_id"] = nxt["event_id"].shift(-1)
    events["next_event_assessable"] = nxt["event_assessable"].shift(-1)
    events["next_start"] = nxt["stress_start_date"].shift(-1)
    events["next_D"] = nxt["D"].shift(-1)
    events["next_S_z"] = nxt["S_z"].shift(-1)
    events["D_prev2"] = np.where(
        events["prior2_known"] == 1,
        (events["prev2_recovery_achieved_ndvi"] == 0).astype(float),
        np.nan,
    )

    keep_keys = set(events.loc[eligible_mask, "event_key"])
    traj = _build_trajectories(basin, events, gm, eligible_mask)
    if not traj.empty:
        traj = traj.merge(rain, on=["date", "grid_id"], how="left")
        traj = traj[traj["event_key"].isin(keep_keys)].copy()
    else:
        traj = pd.DataFrame(columns=["event_key", "rainfall"])

    integrity.update(
        {
            "basin": basin,
            "events": int(len(events)),
            "grids": int(events["grid_key"].nunique()),
            "assessable": int(events["event_assessable"].sum()),
            "prior_known": int(events["prior_known_pre"].sum()),
            "eligible": int(eligible_mask.sum()),
            "D1": int((events.loc[eligible_mask, "D"] == 1).sum()),
            "D0": int((events.loc[eligible_mask, "D"] == 0).sum()),
            "unknown": int((events["inherited_state"] == "unknown").sum()),
            "all3_rec_time": int(events.loc[eligible_mask, "all3_rec_time"].sum()),
            "severity_missing_eligible": int(events.loc[eligible_mask, "max_csi_stress"].isna().sum()),
        }
    )
    return BasinData(events=events, trajectories=traj, integrity=integrity)


def build_all() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    event_frames, traj_frames, checks = [], [], []
    for basin in config.BASINS:
        data = build_basin(basin)
        event_frames.append(data.events)
        traj_frames.append(data.trajectories)
        checks.append(data.integrity)
    events = pd.concat(event_frames, ignore_index=True)
    trajectories = pd.concat(traj_frames, ignore_index=True)
    return events, trajectories, pd.DataFrame(checks)
