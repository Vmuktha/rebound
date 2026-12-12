"""Frozen inputs and identity reconstruction for the v1.1 adjudication.

The implementation_v1 pair file is an immutable input. This module verifies its
SHA-256 manifest, reconstructs the 363 within-grid pairs, and attaches the real
event records. It never re-runs matching and never changes a pair assignment.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import config


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_immutable_v1() -> dict:
    """Verify every output hash recorded in the v1 SHA-256 manifest."""
    manifest_path = config.V1 / "sha256_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing immutable v1 manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text())
    outputs = manifest.get("outputs", {})
    mismatches = []
    missing = []
    for rel, meta in outputs.items():
        path = config.V1 / rel
        if not path.is_file():
            missing.append(rel)
            continue
        if sha256(path) != meta.get("sha256"):
            mismatches.append(rel)
    return {
        "manifest": str(manifest_path.relative_to(config.ROOT)),
        "n_outputs": len(outputs),
        "missing": missing,
        "mismatches": mismatches,
        "immutable": not missing and not mismatches,
    }


def load_v1() -> dict:
    """Load only frozen v1 files needed for adjudication."""
    return {
        "events": pd.read_parquet(config.V1 / "datasets" / "event_history.parquet"),
        "pairs": pd.read_parquet(config.V1 / "datasets" / "matched_pairs.parquet"),
        "outcomes": pd.read_parquet(config.V1 / "datasets" / "recovery_outcomes.parquet"),
        "effects": pd.read_csv(config.V1 / "tables" / "experiment_a_effects.csv"),
        "balance": pd.read_csv(config.V1 / "tables" / "experiment_a_balance.csv"),
        "matching": pd.read_csv(config.V1 / "tables" / "experiment_a_matching_counts.csv"),
        "patterns": pd.read_csv(config.V1 / "tables" / "experiment_b_patterns.csv"),
        "summary": json.loads((config.V1 / "models" / "summary.json").read_text()),
    }


def _event_index(events: pd.DataFrame) -> pd.DataFrame:
    if not events["event_key"].is_unique:
        raise ValueError("event_history event_key is not unique")
    return events.set_index("event_key", drop=False)


def attach_event_fields(pairs: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """Attach genuine event fields to both sides of every pair."""
    index = _event_index(events)
    out = pairs.copy()
    fields = [
        "event_key",
        "event_id",
        "grid_id",
        "grid_key",
        "basin",
        "stress_start_date",
        "stress_end_date",
        "recovery_window_end",
        "prev_recovery_window_end",
        "D",
        "S_z",
        "stress_duration_months",
        "gap_months",
        "pre12_obs",
        "year",
        "month_start",
        "lat",
        "lon",
        "rec_time_ndvi",
        "rec_time_lst",
        "rec_time_sm",
        "recovery_achieved_ndvi",
        "recovery_achieved_lst",
        "recovery_achieved_sm",
        "all3_rec_time",
        "max_srri",
        "pre_ndvi_aligned",
        "pre_lst_aligned",
        "pre_sm_aligned",
    ]
    for side in ("exposed", "control"):
        keys = out[f"{side}_event_key"]
        if not keys.isin(index.index).all():
            missing = keys[~keys.isin(index.index)].head().tolist()
            raise ValueError(f"{side} event keys absent from event_history: {missing}")
        sub = index.loc[keys, fields]
        for field in fields:
            out[f"{side}_{field}"] = sub[field].to_numpy()
    out["event_pair_distance_months"] = (
        (out["exposed_stress_start_date"] - out["control_stress_start_date"]).dt.days / 30.4375
    ).abs()
    out["abs_delta_S_z"] = (out["exposed_S_z"] - out["control_S_z"]).abs()
    return out


def within_pairs(pairs: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """Return and verify the exact frozen 363 within-grid pairs."""
    d = pairs[pairs["set"] == config.WITHIN_SET].copy()
    if len(d) != 363:
        raise ValueError(f"Expected 363 within-grid pairs, found {len(d)}")
    d = attach_event_fields(d, events)
    checks = {
        "pair_id_unique": bool(d["pair_id"].is_unique),
        "exposed_event_unique": bool(d["exposed_event_key"].is_unique),
        "control_event_unique": bool(d["control_event_key"].is_unique),
        "same_grid": bool((d["exposed_grid_key"] == d["control_grid_key"]).all()),
        "different_events": bool((d["exposed_event_key"] != d["control_event_key"]).all()),
        "exposed_D1": bool((d["exposed_D"] == 1).all()),
        "control_D0": bool((d["control_D"] == 0).all()),
        "same_basin": bool((d["exposed_basin"] == d["control_basin"]).all()),
        "same_grid_id": bool((d["exposed_grid_id"] == d["control_grid_id"]).all()),
        "unique_grids": int(d["exposed_grid_key"].nunique()),
        "primary_outcome_complete": bool(
            d[["exposed_recovery_achieved_ndvi", "control_recovery_achieved_ndvi"]]
            .notna()
            .all()
            .all()
        ),
        "prior_window_before_current": bool(
            (
                d["exposed_prev_recovery_window_end"] < d["exposed_stress_start_date"]
            ).all()
            and (
                d["control_prev_recovery_window_end"] < d["control_stress_start_date"]
            ).all()
        ),
    }
    failed = [name for name, ok in checks.items() if isinstance(ok, bool) and not ok]
    if failed:
        raise ValueError(f"Within-grid pair identity checks failed: {failed}")
    return d


def pair_long(
    pairs: pd.DataFrame,
    covariates: tuple[str, ...] | list[str],
) -> pd.DataFrame:
    """Stack matched pairs into two rows per pair for pair fixed-effects models."""
    rows = []
    for _, pair in pairs.iterrows():
        for side, d_value in (("exposed", 1.0), ("control", 0.0)):
            row = {
                "pair_id": pair["pair_id"],
                "set": pair["set"],
                "basin": pair["exposed_basin"],
                "grid_key": pair["exposed_grid_key"],
                "control_grid_key": pair["control_grid_key"],
                "event_key": pair[f"{side}_event_key"],
                "side": side,
                "D": d_value,
                "y": pair[f"{side}_recovery_achieved_ndvi"],
            }
            for covariate in covariates:
                row[covariate] = pair[f"{side}_{covariate}"]
            rows.append(row)
    long = pd.DataFrame(rows)
    long["D"] = long["D"].astype(float)
    long["y"] = pd.to_numeric(long["y"], errors="coerce")
    return long


def all_pairs_for_set(pairs: pd.DataFrame, events: pd.DataFrame, set_name: str) -> pd.DataFrame:
    d = pairs[pairs["set"] == set_name].copy()
    if d.empty:
        raise ValueError(f"No pairs found for set {set_name}")
    return attach_event_fields(d, events)


def smd_from_long(long: pd.DataFrame, covariate: str) -> float:
    """Standardised mean difference exposed minus control in the pair sample."""
    d = long[[covariate, "D"]].dropna()
    a = d.loc[d["D"] == 1, covariate]
    b = d.loc[d["D"] == 0, covariate]
    if len(a) < 2 or len(b) < 2:
        return np.nan
    pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2.0)
    if pooled == 0:
        return 0.0 if a.mean() == b.mean() else np.nan
    return float((a.mean() - b.mean()) / pooled)
