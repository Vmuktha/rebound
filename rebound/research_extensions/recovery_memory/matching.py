"""Pre-specified matching for Experiment A.

The caliper is 0.25 within-basin standard deviations of current-event severity
(``S_z``). Between-grid matching is stratified by basin x S-quintile x
latitude-quintile x longitude-quintile; within-grid matching is an optimal
1:1 assignment inside each exact ``(basin, grid_id)`` block. Neither routine
permits a match outside the caliper, and neither treats the number of exposed
events with a candidate as the number of matched pairs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

from . import config

MATCH_COVARIATES = [
    "S_z",
    "stress_duration_months",
    "gap_months",
    "pre12_obs",
    "lat",
    "lon",
    "year",
    "month_start",
]


def add_strata(events: pd.DataFrame) -> pd.DataFrame:
    df = events.copy()
    for col in ["S_z", "lat", "lon"]:
        df[f"{col}_q"] = (
            df.groupby("basin")[col]
            .transform(lambda s: pd.qcut(s, 5, labels=False, duplicates="drop"))
        )
    df["stratum"] = (
        df["basin"].astype(str)
        + "|"
        + df["S_z_q"].astype("Int64").astype(str)
        + "|"
        + df["lat_q"].astype("Int64").astype(str)
        + "|"
        + df["lon_q"].astype("Int64").astype(str)
    )
    return df


def _pair_row(
    exposed: pd.Series,
    control: pd.Series,
    match_type: str,
    is_self_match: bool,
    distance: float,
    pair_id: str,
    set_name: str,
) -> dict:
    return {
        "pair_id": pair_id,
        "set": set_name,
        "match_type": match_type,
        "is_self_match": bool(is_self_match),
        "exposed_event_key": exposed["event_key"],
        "control_event_key": control["event_key"],
        "basin": exposed["basin"],
        "exposed_grid_key": exposed["grid_key"],
        "control_grid_key": control["grid_key"],
        "exposed_grid_id": exposed["grid_id"],
        "control_grid_id": control["grid_id"],
        "exposed_event_id": int(exposed["event_id"]),
        "control_event_id": int(control["event_id"]),
        "exposed_start": exposed["stress_start_date"],
        "control_start": control["stress_start_date"],
        "exposed_S": float(exposed["max_csi_stress"]),
        "control_S": float(control["max_csi_stress"]),
        "abs_delta_S_z": float(distance),
        "exposed_D": float(exposed["D"]),
        "control_D": float(control["D"]),
    }


def between_grid_match(
    events: pd.DataFrame,
    caliper: float = config.CALIPER_SD,
    ratio: int = config.MATCH_RATIO,
    with_replacement: bool = False,
    set_name: str = "A2_between_primary",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Match inside exact strata.

    Primary: optimal 1:1 assignment per stratum (maximum cardinality, then
    minimum total severity distance) without replacement. Sensitivity:
    nearest-neighbour 1:``ratio`` with replacement.
    """
    d1 = events[events["D"] == 1].copy()
    d0 = events[events["D"] == 0].copy()
    rows: list[dict] = []
    diagnostics: list[dict] = []
    pair_counter = 0

    if with_replacement:
        candidates = {}
        for idx, row in d1.iterrows():
            pool = d0[(d0["stratum"] == row["stratum"]) & (d0["grid_key"] != row["grid_key"])]
            pool = pool[(pool["S_z"] - row["S_z"]).abs() <= caliper + 1e-12]
            candidates[idx] = pool
        order = sorted(d1.index, key=lambda i: (len(candidates[i]), d1.loc[i, "stress_start_date"]))
        for idx in order:
            exposed = d1.loc[idx]
            pool = candidates[idx]
            if pool.empty:
                diagnostics.append(
                    {
                        "exposed_event_key": exposed["event_key"],
                        "basin": exposed["basin"],
                        "matched": 0,
                        "reason": "no_candidate_in_stratum_and_caliper",
                    }
                )
                continue
            pool = pool.assign(dist=(pool["S_z"] - exposed["S_z"]).abs()).sort_values(
                ["dist", "gap_months", "stress_start_date"]
            )
            chosen = pool.head(ratio)
            for _, control in chosen.iterrows():
                distance = abs(float(control["S_z"]) - float(exposed["S_z"]))
                if distance > caliper + 1e-12:
                    continue
                pair_counter += 1
                rows.append(
                    _pair_row(
                        exposed,
                        control,
                        "between_grid",
                        False,
                        distance,
                        f"{set_name}-{pair_counter:05d}",
                        set_name,
                    )
                )
        return pd.DataFrame(rows), pd.DataFrame(diagnostics)

    # Primary optimal assignment, stratum by stratum.
    for stratum, block in d1.groupby("stratum", sort=True):
        exposed_block = block.sort_values(["stress_start_date", "event_key"])
        controls = d0[d0["stratum"] == stratum].sort_values(["stress_start_date", "event_key"])
        if controls.empty:
            for _, exposed in exposed_block.iterrows():
                diagnostics.append(
                    {
                        "exposed_event_key": exposed["event_key"],
                        "basin": exposed["basin"],
                        "matched": 0,
                        "reason": "no_control_in_exact_stratum",
                    }
                )
            continue
        cost = np.abs(
            exposed_block["S_z"].to_numpy()[:, None] - controls["S_z"].to_numpy()[None, :]
        )
        same_grid = (
            exposed_block["grid_key"].to_numpy()[:, None]
            == controls["grid_key"].to_numpy()[None, :]
        )
        feasible = (cost <= caliper + 1e-12) & (~same_grid)
        work = np.where(feasible, cost, 1e6)
        row_ind, col_ind = linear_sum_assignment(work)
        matched_exposed: set[str] = set()
        for i, j in zip(row_ind, col_ind):
            if not feasible[i, j]:
                continue
            exposed = exposed_block.iloc[i]
            control = controls.iloc[j]
            matched_exposed.add(exposed["event_key"])
            pair_counter += 1
            rows.append(
                _pair_row(
                    exposed,
                    control,
                    "between_grid",
                    False,
                    float(cost[i, j]),
                    f"{set_name}-{pair_counter:05d}",
                    set_name,
                )
            )
        for _, exposed in exposed_block.iterrows():
            if exposed["event_key"] not in matched_exposed:
                diagnostics.append(
                    {
                        "exposed_event_key": exposed["event_key"],
                        "basin": exposed["basin"],
                        "matched": 0,
                        "reason": "no_available_control_within_caliper",
                    }
                )
    return pd.DataFrame(rows), pd.DataFrame(diagnostics)


def within_grid_match(
    events: pd.DataFrame,
    caliper: float = config.CALIPER_SD,
    set_name: str = "A1_within_primary",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Optimal 1:1 assignment inside each exact grid block, with caliper."""
    rows: list[dict] = []
    diagnostics: list[dict] = []
    pair_counter = 0
    for grid_key, block in events.groupby("grid_key", sort=True):
        d1 = block[block["D"] == 1].sort_values(["stress_start_date", "event_id"])
        d0 = block[block["D"] == 0].sort_values(["stress_start_date", "event_id"])
        if d1.empty or d0.empty:
            continue
        cost = np.abs(d1["S_z"].to_numpy()[:, None] - d0["S_z"].to_numpy()[None, :])
        feasible = cost <= caliper + 1e-12
        if not feasible.any():
            diagnostics.append(
                {
                    "grid_key": grid_key,
                    "basin": block["basin"].iloc[0],
                    "n_D1": len(d1),
                    "n_D0": len(d0),
                    "matched": 0,
                    "reason": "no_pair_within_caliper",
                }
            )
            continue
        big = 1e6
        work = np.where(feasible, cost, big)
        row_ind, col_ind = linear_sum_assignment(work)
        matched = 0
        for i, j in zip(row_ind, col_ind):
            if not feasible[i, j]:
                continue
            exposed = d1.iloc[i]
            control = d0.iloc[j]
            distance = float(cost[i, j])
            pair_counter += 1
            matched += 1
            rows.append(
                _pair_row(
                    exposed,
                    control,
                    "within_grid",
                    True,
                    distance,
                    f"{set_name}-{pair_counter:05d}",
                    set_name,
                )
            )
        diagnostics.append(
            {
                "grid_key": grid_key,
                "basin": block["basin"].iloc[0],
                "n_D1": len(d1),
                "n_D0": len(d0),
                "matched": matched,
                "reason": "" if matched else "no_pair_within_caliper",
            }
        )
    return pd.DataFrame(rows), pd.DataFrame(diagnostics)


def compose_all_pairs(
    within: pd.DataFrame, between: pd.DataFrame, set_name: str = "A_all_primary"
) -> pd.DataFrame:
    """One preferred pair per exposed event: self-match first, then between-grid."""
    if within.empty:
        combined = between.copy()
    else:
        self_exposed = set(within["exposed_event_key"])
        rest = between[~between["exposed_event_key"].isin(self_exposed)]
        combined = pd.concat([within, rest], ignore_index=True)
    combined = combined.copy()
    combined["set"] = set_name
    combined["pair_id"] = [f"{set_name}-{i:05d}" for i in range(1, len(combined) + 1)]
    return combined


def balance_table(
    events: pd.DataFrame,
    pairs: pd.DataFrame,
    covariates: list[str] = MATCH_COVARIATES,
) -> pd.DataFrame:
    """SMD before matching (all eligible) and after matching (pair members)."""
    from .stats import smd

    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        base = events if basin == "POOLED" else events[events["basin"] == basin]
        pair_sub = pairs if basin == "POOLED" else pairs[pairs["basin"] == basin]
        if pair_sub.empty:
            continue
        exposed_keys = set(pair_sub["exposed_event_key"])
        control_keys = set(pair_sub["control_event_key"])
        for cov in covariates:
            if cov not in events.columns:
                continue
            before = smd(base.loc[base["D"] == 1, cov], base.loc[base["D"] == 0, cov])
            after = smd(
                events.loc[events["event_key"].isin(exposed_keys), cov],
                events.loc[events["event_key"].isin(control_keys), cov],
            )
            rows.append(
                {
                    "basin": basin,
                    "covariate": cov,
                    "smd_before": before,
                    "smd_after": after,
                    "n_exposed_after": len(exposed_keys),
                    "n_control_after": len(control_keys),
                    "abs_after_below_target": bool(
                        np.isfinite(after) and abs(after) < config.BALANCE_TARGET
                    ),
                }
            )
    return pd.DataFrame(rows)
