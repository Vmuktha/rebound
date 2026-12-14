"""Read-only data access for the refreshed REBOUND Stage 3/4/5 outputs.

This module is the single source of truth for both the HTTP API and any other
consumer. It never recomputes science and never fabricates values: missing
files or columns are reported as unavailable instead of being invented.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
LAYER0 = ROOT / "results" / "corrected" / "phase5-v1"
LAYER1 = ROOT / "results" / "corrected" / "layer1-v2-final"
STAGE3 = ROOT / "results" / "corrected" / "stage3-v2-final"
STAGE4 = ROOT / "results" / "corrected" / "stage4-v2-final"
STAGE5 = ROOT / "results" / "corrected" / "stage5-v2-final"
RECOVERY = ROOT / "results" / "research_extensions" / "recovery_memory" / "implementation_v1"
RECOVERY_V1_1 = ROOT / "results" / "research_extensions" / "recovery_memory" / "implementation_v1_1"

# The consolidated Layer 0 summary selects a specific run for each basin. Some
# basins were deliberately re-run after the first pass; the selected run is the
# authoritative one and is recorded in six_basin_layer0_summary.csv.
LAYER0_SELECTED_RUN = {
    "godavari": "godavari-layer0",
    "kaveri": "kaveri-layer0",
    "krishna": "krishna-layer0",
    "narmada": "narmada-layer0-rerun",
    "sabarmati": "sabarmati-layer0",
    "mahanadi": "mahanadi-layer0-rerun",
}

BASINS = ("godavari", "kaveri", "krishna", "narmada", "sabarmati", "mahanadi")
DIR_NAME = {"mahanadi": "mahanadi-pilot"}
COVERAGE = {
    "godavari": "available-data",
    "kaveri": "available-data",
    "krishna": "available-data",
    "narmada": "available-data",
    "sabarmati": "available-data",
    "mahanadi": "limited-AOI pilot",
}
COVERAGE_NOTE = {
    "available-data": "Available Layer 0 coverage; not independently established complete geographic basin coverage.",
    "limited-AOI pilot": "Limited-AOI pilot; NOT full-basin coverage.",
}

_CACHE: dict[str, tuple[float, Any]] = {}


def _read_csv(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    key = str(path)
    mtime = path.stat().st_mtime
    cached = _CACHE.get(key)
    if cached and cached[0] == mtime:
        return cached[1]
    frame = pd.read_csv(path, low_memory=False)
    _CACHE[key] = (mtime, frame)
    return frame


def _read_json(path: Path) -> dict | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _read_parquet(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    key = str(path)
    mtime = path.stat().st_mtime
    cached = _CACHE.get(key)
    if cached and cached[0] == mtime:
        return cached[1]
    frame = pd.read_parquet(path)
    _CACHE[key] = (mtime, frame)
    return frame


def _records(frame: pd.DataFrame | None, columns: list[str] | None = None) -> list[dict]:
    if frame is None:
        return []
    if columns:
        columns = [c for c in columns if c in frame.columns]
        frame = frame[columns]
    out = frame.where(pd.notna(frame), None)
    return out.to_dict(orient="records")


def _norm(basin: str) -> str:
    basin = basin.strip().lower()
    if basin not in BASINS:
        raise KeyError(f"Unknown basin: {basin}")
    return basin


def available_stages() -> dict:
    return {
        "layer0": (LAYER0 / "consolidated-layer0-selected" / "six_basin_layer0_summary.csv").is_file(),
        "layer1": (LAYER1 / "combined" / "combined_provenance_manifest.json").is_file(),
        "stage3": (STAGE3 / "stage3_manifest.json").is_file(),
        "stage4": (STAGE4 / "stage4_manifest.json").is_file(),
        "stage5": (STAGE5 / "stage5_manifest.json").is_file(),
        "recovery_memory": (RECOVERY / "models" / "summary.json").is_file(),
        "recovery_memory_v1_1": (RECOVERY_V1_1 / "provenance_manifest.json").is_file(),
    }


def health() -> dict:
    stages = available_stages()
    key_stages = ("layer0", "layer1", "stage3", "recovery_memory", "recovery_memory_v1_1")
    ready = sum(1 for key in key_stages if stages.get(key))
    return {
        "status": "ok" if ready == len(key_stages) else ("degraded" if ready else "unavailable"),
        "service": "rebound-api",
        "stages": stages,
        "data_root": str(ROOT),
        "checked_utc": pd.Timestamp.utcnow().isoformat(),
    }


def list_basins() -> list[dict]:
    summary = _read_csv(STAGE3 / "stage3_basin_summary.csv")
    out = []
    for basin in BASINS:
        row: dict[str, Any] = {
            "basin": basin,
            "coverage": COVERAGE[basin],
            "coverage_note": COVERAGE_NOTE[COVERAGE[basin]],
            "available": False,
        }
        if summary is not None:
            match = summary[summary["basin"] == basin]
            if not match.empty:
                record = match.iloc[0]
                row.update(
                    {
                        "available": True,
                        "grids": int(record["grids"]),
                        "grids_complete_features": int(record["grids_complete_features"]),
                        "clusters": int(record["clusters"]),
                        "afri_mean": _num(record.get("afri_mean")),
                        "extreme_fragility_rate": _num(record.get("extreme_fragility_rate")),
                        "curvature_strength": _num(record.get("curvature_strength")),
                    }
                )
        out.append(row)
    return out


def _num(value: Any) -> float | None:
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f:  # NaN
        return None
    return f


def basin_summary(basin: str) -> dict:
    basin = _norm(basin)
    summary = _read_csv(STAGE3 / "stage3_basin_summary.csv")
    if summary is None:
        raise FileNotFoundError("Stage 3 outputs are not available")
    match = summary[summary["basin"] == basin]
    if match.empty:
        raise KeyError(f"No Stage 3 summary for basin: {basin}")
    row = match.iloc[0]
    result = {
        "basin": basin,
        "coverage": COVERAGE[basin],
        "coverage_note": COVERAGE_NOTE[COVERAGE[basin]],
        "stage3": {k: _num(v) if isinstance(v, (int, float)) else v for k, v in row.to_dict().items()},
    }
    # Stage 4 additions.
    stability = _read_csv(STAGE4 / "structural_stability.csv")
    if stability is not None:
        smatch = stability[stability["basin"] == basin]
        if not smatch.empty:
            result["stability"] = {
                k: _num(v) if isinstance(v, (int, float)) else v for k, v in smatch.iloc[0].to_dict().items()
            }
    ml = _read_csv(STAGE4 / "cross_basin_ml.csv")
    if ml is not None:
        mmatch = ml[ml["test_basin"] == basin]
        if not mmatch.empty:
            result["cross_basin_ml"] = {
                k: _num(v) if isinstance(v, (int, float)) else v for k, v in mmatch.iloc[0].to_dict().items()
            }
    inter = _read_csv(STAGE5 / "tables" / "intervention_scenarios.csv")
    if inter is not None:
        imatch = inter[inter["basin"] == basin]
        if not imatch.empty:
            result["intervention"] = {
                k: _num(v) if isinstance(v, (int, float)) else v for k, v in imatch.iloc[0].to_dict().items()
            }
    return result


def comparison() -> list[dict]:
    frame = _read_csv(STAGE5 / "tables" / "six_basin_comparison.csv")
    if frame is None:
        frame = _read_csv(STAGE3 / "stage3_basin_summary.csv")
    return _records(frame)


def grid_features(basin: str, limit: int | None = 500, sort: str = "afri") -> dict:
    basin = _norm(basin)
    frame = _read_csv(STAGE3 / "stage3_grid_features.csv")
    if frame is None:
        raise FileNotFoundError("Stage 3 grid features are not available")
    frame = frame[frame["basin"] == basin].copy()
    if frame.empty:
        raise KeyError(f"No grid features for basin: {basin}")
    if sort in frame.columns:
        frame = frame.sort_values(sort, ascending=False, na_position="last")
    total = int(len(frame))
    if limit is not None and limit > 0:
        frame = frame.head(limit)
    columns = [
        "grid_id", "lat", "lon", "coverage", "rdi_ndvi", "rdi_lst", "rdi_sm",
        "srri", "failure_frequency", "stress_frequency", "true_recovery_duration",
        "rdi_ndvi_pct", "rdi_lst_pct", "rdi_sm_pct", "srri_pct", "extreme_fragility",
        "cluster", "lambda_r", "afri", "curvature_strength", "interaction_strength",
    ]
    return {"basin": basin, "total": total, "returned": int(len(frame)), "rows": _records(frame, columns)}


def fragility_surface(basin: str) -> dict:
    basin = _norm(basin)
    frame = _read_csv(STAGE3 / f"fragility_surface_{basin}.csv")
    if frame is None:
        raise FileNotFoundError(f"No fragility surface for basin: {basin}")
    return {"basin": basin, "shape": list(frame.shape), "surface": frame.to_numpy(float).tolist()}


def clusters(basin: str) -> dict:
    basin = _norm(basin)
    labels = _read_csv(STAGE3 / f"clusters_{basin}.csv")
    selection = _read_csv(STAGE3 / "cluster_selection.csv")
    if labels is None:
        raise FileNotFoundError(f"No cluster labels for basin: {basin}")
    profile_columns = [
        "cluster", "grid_id", "rdi_ndvi_pct", "rdi_lst_pct", "rdi_sm_pct",
        "failure_frequency_pct", "stress_frequency_pct", "true_recovery_duration_pct",
        "extreme_fragility",
    ]
    profiles = []
    usable = labels.dropna(subset=["cluster"])
    group_cols = [c for c in profile_columns if c in usable.columns and c not in ("grid_id", "cluster")]
    if group_cols:
        agg = usable.groupby("cluster")[group_cols].mean()
        agg["n_grids"] = usable.groupby("cluster").size()
        profiles = _records(agg.reset_index())
    selection_rows = []
    if selection is not None:
        selection_rows = _records(selection[selection["basin"] == basin])
    return {
        "basin": basin,
        "labels": _records(labels, ["grid_id", "cluster"]),
        "profiles": profiles,
        "selection": selection_rows,
    }


def validation(basin: str) -> dict:
    basin = _norm(basin)
    spi = _read_csv(STAGE4 / "spi_validation.csv")
    spi_rows = _records(spi[spi["basin"] == basin]) if spi is not None else []
    stabil = _read_csv(STAGE4 / "structural_stability.csv")
    stabil_rows = _records(stabil[stabil["basin"] == basin]) if stabil is not None else []
    ml = _read_csv(STAGE4 / "cross_basin_ml.csv")
    ml_rows = _records(ml[ml["test_basin"] == basin]) if ml is not None else []
    reconstruction = _read_csv(STAGE4 / "cross_basin_ml_reconstruction.csv")
    reconstruction_rows = (
        _records(reconstruction[reconstruction["test_basin"] == basin])
        if reconstruction is not None
        else []
    )
    afri_auc = _read_csv(STAGE4 / "afri_descriptive_auc.csv")
    afri_auc_rows = _records(afri_auc[afri_auc["basin"] == basin]) if afri_auc is not None else []
    coverage = _read_csv(STAGE4 / "missingness_coverage.csv")
    coverage_rows = _records(coverage[coverage["basin"] == basin]) if coverage is not None else []
    temporal = _read_csv(STAGE4 / "temporal_consistency.csv")
    temporal_rows = _records(temporal[temporal["basin"] == basin]) if temporal is not None else []
    return {
        "basin": basin,
        "spi": spi_rows,
        "structural_stability": stabil_rows,
        "cross_basin_ml": ml_rows,
        "cross_basin_ml_reconstruction": reconstruction_rows,
        "afri_descriptive_auc": afri_auc_rows,
        "coverage": coverage_rows,
        "temporal": temporal_rows,
    }


def intervention(basin: str) -> dict:
    basin = _norm(basin)
    frame = _read_csv(STAGE5 / "tables" / "intervention_scenarios.csv")
    if frame is None:
        raise FileNotFoundError("Stage 5 intervention scenarios are not available")
    match = frame[frame["basin"] == basin]
    if match.empty:
        raise KeyError(f"No intervention scenario for basin: {basin}")
    return {"basin": basin, "scenario": _records(match)[0]}


def timeseries(basin: str) -> dict:
    basin = _norm(basin)
    path = LAYER1 / DIR_NAME.get(basin, basin) / "basin_monthly_srri.csv"
    frame = _read_csv(path)
    if frame is None:
        raise FileNotFoundError(f"No monthly SRRI series for basin: {basin}")
    columns = [
        "date", "srri_mean_in_window", "srri_median_in_window",
        "n_recovery_window_grids", "n_recovery_failure_grids",
        "n_persistent_degradation_grids", "n_events_started",
    ]
    frame = frame.sort_values("date")
    return {"basin": basin, "rows": _records(frame, columns)}


def manifests() -> dict:
    return {
        "layer1": _read_json(LAYER1 / "combined" / "combined_provenance_manifest.json"),
        "stage3": _read_json(STAGE3 / "stage3_manifest.json"),
        "stage4": _read_json(STAGE4 / "stage4_manifest.json"),
        "stage5": _read_json(STAGE5 / "stage5_manifest.json"),
    }


def document(name: str) -> str:
    allowed = {
        "results": STAGE5 / "RESULTS_AND_INTERPRETATION.md",
        "reproducibility": STAGE5 / "REPRODUCIBILITY.md",
        "methodology": STAGE5 / "METHODOLOGY.md",
        "limitations": STAGE5 / "LIMITATIONS.md",
    }
    if name not in allowed:
        raise KeyError(f"Unknown document: {name}")
    path = allowed[name]
    if not path.is_file():
        raise FileNotFoundError(f"Document not available: {name}")
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Recovery Memory & Twin-Drought extension (Prompt 2).
# ---------------------------------------------------------------------------

RECOVERY_PAIR_COLUMNS = [
    "pair_id",
    "set",
    "match_type",
    "is_self_match",
    "basin",
    "exposed_event_key",
    "control_event_key",
    "exposed_grid_key",
    "control_grid_key",
    "exposed_grid_id",
    "control_grid_id",
    "exposed_event_id",
    "control_event_id",
    "exposed_start",
    "control_start",
    "exposed_S",
    "control_S",
    "abs_delta_S_z",
    "exposed_D",
    "control_D",
]

RECOVERY_TRAJECTORY_COLUMNS = [
    "date",
    "rel_month",
    "phase",
    "observed",
    "ndvi",
    "lst",
    "soil_moisture",
    "rainfall",
    "rrm_low_ndvi",
    "rrm_high_ndvi",
    "rrm_low_lst",
    "rrm_high_lst",
    "rrm_low_soil_moisture",
    "rrm_high_soil_moisture",
]


def recovery_memory_available() -> bool:
    return (RECOVERY / "models" / "summary.json").is_file()


def recovery_memory_summary() -> dict:
    summary = _read_json(RECOVERY / "models" / "summary.json")
    if summary is None:
        raise FileNotFoundError("Recovery Memory implementation outputs are not available")
    config_payload = _read_json(RECOVERY / "models" / "config.json") or {}
    return {
        "summary": summary,
        "parameters": config_payload,
        "tables": {
            "feasibility_reconciliation": _records(
                _read_csv(RECOVERY / "tables" / "feasibility_reconciliation.csv")
            ),
            "sample_flow": _records(_read_csv(RECOVERY / "tables" / "sample_flow.csv")),
            "matching_counts": _records(
                _read_csv(RECOVERY / "tables" / "experiment_a_matching_counts.csv")
            ),
            "exposure_sensitivity": _records(
                _read_csv(RECOVERY / "tables" / "experiment_a_exposure_sensitivity.csv")
            ),
            "effects_pooled": _records(
                _read_csv(RECOVERY / "tables" / "experiment_a_effects.csv")
            ),
            "balance": _records(_read_csv(RECOVERY / "tables" / "experiment_a_balance.csv")),
            "patterns": _records(_read_csv(RECOVERY / "tables" / "experiment_b_patterns.csv")),
            "indicator_times": _records(
                _read_csv(RECOVERY / "tables" / "experiment_b_indicator_times.csv")
            ),
            "multinomial": _records(
                _read_csv(RECOVERY / "tables" / "experiment_b_multinomial.csv")
            ),
            "temporal": _records(_read_csv(RECOVERY / "tables" / "experiment_d_temporal.csv")),
            "lobo": _records(_read_csv(RECOVERY / "tables" / "experiment_d_lobo.csv")),
            "permutation": _records(
                _read_csv(RECOVERY / "tables" / "experiment_d_permutation.csv")
            ),
            "placebos": _records(_read_csv(RECOVERY / "tables" / "experiment_d_placebos.csv")),
            "next_d_relation": _records(
                _read_csv(RECOVERY / "tables" / "experiment_d_next_d_relation.csv")
            ),
            "phase_space": _records(
                _read_csv(RECOVERY / "tables" / "phase_space_aggregate.csv")
            ),
            "basin_atlas": _records(_read_csv(RECOVERY / "tables" / "basin_atlas.csv")),
        },
        "documents": [
            "README.md",
            "methodology.md",
            "results.md",
            "limitations_and_assumptions.md",
            "data_dictionary.md",
            "final_audit.md",
        ],
    }


def recovery_memory_pairs(
    basin: str | None = None,
    set_name: str | None = None,
    limit: int | None = 100,
) -> dict:
    # ``POOLED`` is a dashboard label, not a basin directory. Treat it as "all
    # basins" rather than rejecting it.
    basin_key = None
    if basin is not None and basin.strip().lower() != "pooled":
        basin_key = _norm(basin)
    frame = _read_parquet(RECOVERY / "dashboard" / "pairs.parquet")
    if frame is None:
        raise FileNotFoundError("Recovery Memory matched pairs are not available")
    if basin_key is not None:
        frame = frame[frame["basin"] == basin_key]
    if set_name is not None:
        frame = frame[frame["set"] == set_name]
    total = int(len(frame))
    if limit is not None and limit > 0:
        frame = frame.head(limit)
    return {
        "total": total,
        "returned": int(len(frame)),
        "basin": basin_key,
        "set": set_name,
        "pairs": _records(frame, RECOVERY_PAIR_COLUMNS),
    }


def recovery_memory_pair(pair_id: str) -> dict:
    frame = _read_parquet(RECOVERY / "dashboard" / "pairs.parquet")
    if frame is None:
        raise FileNotFoundError("Recovery Memory matched pairs are not available")
    match = frame[frame["pair_id"] == pair_id]
    if match.empty:
        raise KeyError(f"Unknown Recovery Memory pair: {pair_id}")
    pair = _records(match, RECOVERY_PAIR_COLUMNS)[0]
    trajectories = _read_parquet(RECOVERY / "datasets" / "trajectories.parquet")
    if trajectories is None:
        raise FileNotFoundError("Recovery Memory trajectories are not available")
    series = {}
    for side in ("exposed", "control"):
        event_key = pair[f"{side}_event_key"]
        piece = trajectories[trajectories["event_key"] == event_key].sort_values("rel_month")
        rows = _records(piece, RECOVERY_TRAJECTORY_COLUMNS)
        # The label is explicit for every point: these are observed grid-months.
        for row in rows:
            row["provenance"] = "observed grid-month" if row.get("observed") == 1 else "not observed"
        series[side] = {
            "event_key": event_key,
            "grid_key": pair[f"{side}_grid_key"],
            "grid_id": pair[f"{side}_grid_id"],
            "event_id": pair[f"{side}_event_id"],
            "rows": rows,
        }
    return {
        "pair": pair,
        "series": series,
        "provenance": {
            "observed": "NDVI, LST, soil moisture and rainfall are observed grid-month values from the immutable corrected outputs.",
            "derived": "rel_month, phase and the RRM low/high bands are derived from the observed dates and reference model.",
            "estimated": "Matched risk differences live in experiment_a_effects.csv; they are not attached to an individual pair.",
            "exploratory": "Phase-space geometry and the S x D interaction are exploratory and are not plotted as pair-level observations.",
        },
    }


def recovery_memory_document(name: str) -> str:
    allowed = {
        "readme": "README.md",
        "methodology": "methodology.md",
        "results": "results.md",
        "limitations": "limitations_and_assumptions.md",
        "data_dictionary": "data_dictionary.md",
        "audit": "final_audit.md",
    }
    if name not in allowed:
        raise KeyError(f"Unknown Recovery Memory document: {name}")
    path = RECOVERY / allowed[name]
    if not path.is_file():
        raise FileNotFoundError(f"Document not available: {name}")
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Layer 0, Layer 1 and Stage 3 research views.
# ---------------------------------------------------------------------------

LAYER0_CAVEATS = {
    "godavari": (
        "July LST coverage is seasonally partial in most grids. Missing July LST "
        "cells remain unknown; they are not imputed or treated as normal."
    ),
    "kaveri": (
        "3,463 aligned grids; 8 grids lack soil-moisture observations and are "
        "excluded from Layer 1 complete-case processing, not imputed."
    ),
    "krishna": "Available-data coverage; not independently established as complete geographic coverage.",
    "narmada": "Available-data coverage; selected run is narmada-layer0-rerun.",
    "sabarmati": "Available-data coverage; not independently established as complete geographic coverage.",
    "mahanadi": (
        "Limited-AOI pilot of 1,102 grids. This is NOT full-basin coverage; do "
        "not compare its rates as a basin-wide estimate."
    ),
}

LAYER1_FACTS = {
    "rdi_direction": {
        "ndvi": "lower_is_stress",
        "lst": "higher_is_stress",
        "soil_moisture": "lower_is_stress",
    },
    "rrm": {
        "method": "per-calendar-month median/IQR envelope",
        "gamma": 0.75,
        "min_samples": 8,
        "min_width": 0.05,
    },
    "rdi": (
        "One-sided adverse deviation outside the per-grid, per-calendar-month "
        "RRM envelope. Inside the envelope and on the favourable side debt is "
        "exactly zero. Unavailable baselines or observations are unknown (NaN)."
    ),
    "cumulative": (
        "Event-local accumulation of instantaneous RDI inside one recovery "
        "window. It resets at each new event and outside the recovery window."
    ),
    "failure": (
        "Failure is a separate event-level assessment: persistent degradation "
        "uses a 4-month direction-aware adverse slope, and recovery failure "
        "combines delayed/failed recovery. Unassessable events are never counted "
        "as successes or failures."
    ),
    "srri": (
        "Unweighted mean of the three RDI indicators with propagate-missing "
        "policy. SRRI is defined only inside active recovery windows; a missing "
        "component makes SRRI unknown."
    ),
    "scope": (
        "Descriptive recovery diagnostics. They do not establish causal "
        "attribution, area-weighted basin risk, or statistical significance."
    ),
}


def _layer0_dir(basin: str) -> Path:
    return LAYER0 / LAYER0_SELECTED_RUN[basin]


def _json_scalar_summary(payload: dict | None, keys: list[str]) -> dict:
    if not payload:
        return {}
    return {key: payload.get(key) for key in keys if key in payload}


def layer0_summary() -> dict:
    summary_path = LAYER0 / "consolidated-layer0-selected" / "six_basin_layer0_summary.csv"
    frame = _read_csv(summary_path)
    if frame is None:
        raise FileNotFoundError("Layer 0 consolidated summary is not available")
    manifest = _read_json(LAYER0 / "consolidated-layer0-selected" / "summary_manifest.json") or {}
    per_basin = []
    for basin in BASINS:
        row = frame[frame["basin"] == basin]
        if row.empty:
            continue
        record = _records(row)[0]
        run_manifest = _read_json(_layer0_dir(basin) / "run_manifest.json") or {}
        record["selected_run"] = LAYER0_SELECTED_RUN[basin]
        record["run_status"] = run_manifest.get("status")
        record["run_created_utc"] = run_manifest.get("created_utc")
        record["config_sha256"] = run_manifest.get("config_sha256")
        record["coverage"] = COVERAGE[basin]
        record["coverage_caveat"] = LAYER0_CAVEATS[basin]
        per_basin.append(record)
    return {
        "summary": _records(frame),
        "per_basin": per_basin,
        "manifest": manifest,
        "source": str(summary_path.relative_to(ROOT)),
        "notes": [
            "Layer 0 is stress detection only. It does not compute RDI, SRRI, fragility, or validation.",
            "The consolidated summary is a selected-run summary; individual run manifests are hash-recorded.",
            "Incomplete or missing grid-months remain unknown and are not imputed.",
        ],
    }


def layer0_basin(basin: str) -> dict:
    basin = _norm(basin)
    summary = _read_csv(LAYER0 / "consolidated-layer0-selected" / "six_basin_layer0_summary.csv")
    if summary is None:
        raise FileNotFoundError("Layer 0 consolidated summary is not available")
    match = summary[summary["basin"] == basin]
    if match.empty:
        raise KeyError(f"No Layer 0 summary for basin: {basin}")
    base = _layer0_dir(basin) / basin
    coverage = _read_csv(base / "alignment_coverage_by_grid.csv")
    if coverage is None:
        raise FileNotFoundError(f"Layer 0 coverage file is not available for {basin}")
    coverage = coverage.copy()
    numeric = coverage["complete_case_fraction"].astype(float)
    bins = [0.0, 0.90, 0.95, 0.975, 0.99, 1.0000001]
    labels = ["≤0.90", "0.90–0.95", "0.95–0.975", "0.975–0.99", "0.99–1.00"]
    histogram = (
        pd.cut(numeric, bins=bins, labels=labels, include_lowest=True)
        .value_counts()
        .reindex(labels)
        .fillna(0)
        .astype(int)
        .rename_axis("complete_case_fraction_bin")
        .reset_index(name="grids")
    )
    missing_totals = {
        column: int(coverage[column].fillna(0).sum())
        for column in ("rainfall_missing", "ndvi_missing", "lst_missing", "soil_moisture_missing")
        if column in coverage.columns
    }
    # Monthly observation coverage is derived from the aligned grid-month table.
    aligned_path = base / "aligned_grid_month.csv"
    monthly: list[dict] = []
    july_lst_partial_grids = None
    if aligned_path.is_file():
        aligned = pd.read_csv(
            aligned_path,
            usecols=["grid_id", "date", "rainfall", "ndvi", "lst", "soil_moisture"],
        )
        aligned["date"] = pd.to_datetime(aligned["date"])
        grouped = aligned.groupby("date")
        monthly_frame = pd.DataFrame(
            {
                "date": grouped.size().index.strftime("%Y-%m-%d"),
                "grids": grouped.size().to_numpy(),
                "rainfall_observed": grouped["rainfall"].apply(lambda s: int(s.notna().sum())).to_numpy(),
                "ndvi_observed": grouped["ndvi"].apply(lambda s: int(s.notna().sum())).to_numpy(),
                "lst_observed": grouped["lst"].apply(lambda s: int(s.notna().sum())).to_numpy(),
                "soil_moisture_observed": grouped["soil_moisture"].apply(lambda s: int(s.notna().sum())).to_numpy(),
            }
        )
        monthly = _records(monthly_frame)
        july = aligned[aligned["date"].dt.month == 7]
        if not july.empty and "lst" in july.columns:
            per_grid = july.groupby("grid_id")["lst"].apply(lambda s: int(s.notna().sum()))
            july_lst_partial_grids = int(((per_grid > 0) & (per_grid < july["date"].dt.year.nunique())).sum())
            all_missing = int((per_grid == 0).sum())
        else:
            all_missing = None
    else:
        all_missing = None
    record = _records(match)[0]
    record["coverage"] = COVERAGE[basin]
    record["coverage_caveat"] = LAYER0_CAVEATS[basin]
    return {
        "basin": basin,
        "coverage": COVERAGE[basin],
        "coverage_note": COVERAGE_NOTE[COVERAGE[basin]],
        "caveat": LAYER0_CAVEATS[basin],
        "summary": {k: _num(v) if isinstance(v, (int, float)) else v for k, v in record.items()},
        "coverage_histogram": _records(histogram),
        "missing_totals": missing_totals,
        "monthly": monthly,
        "july_lst_partial_grids": july_lst_partial_grids,
        "july_lst_all_missing_grids": all_missing,
        "selected_run": LAYER0_SELECTED_RUN[basin],
        "run_manifest": _read_json(_layer0_dir(basin) / "run_manifest.json"),
    }


def layer1_summary() -> dict:
    comparison = _read_csv(LAYER1 / "combined" / "basin_comparison_table.csv")
    cross = _read_csv(LAYER1 / "combined" / "cross_basin_srri_summary.csv")
    diagnostics = _read_csv(LAYER1 / "combined" / "per_basin_indicator_diagnostics.csv")
    events = _read_csv(LAYER1 / "combined" / "combined_event_summary.csv")
    aggregate = None
    if events is not None:
        working = events.copy()
        for column in (
            "recovery_achieved",
            "recovery_failure",
            "persistent_degradation",
            "delayed_recovery_failure",
            "false_recovery",
        ):
            if column in working.columns:
                working[column] = pd.to_numeric(working[column], errors="coerce").fillna(0)
        agg = {
            "events": ("event_id", "size"),
            "assessable_events": ("event_assessable", lambda s: int(pd.to_numeric(s, errors="coerce").fillna(0).sum())),
            "recovery_achieved": ("recovery_achieved", "sum"),
            "recovery_failure": ("recovery_failure", "sum"),
            "persistent_degradation": ("persistent_degradation", "sum"),
            "delayed_recovery_failure": ("delayed_recovery_failure", "sum"),
            "false_recovery": ("false_recovery", "sum"),
        }
        agg = {key: value for key, value in agg.items() if value[0] in working.columns}
        aggregate = working.groupby(["basin", "indicator"], as_index=False).agg(**agg)
    execution = _read_json(LAYER1 / "combined" / "six_basin_execution_summary.json") or {}
    validation = _read_json(LAYER1 / "combined" / "validation_summary.json") or {}
    basin_manifests = {}
    for basin in BASINS:
        record = _read_json(LAYER1 / DIR_NAME.get(basin, basin) / "run_manifest.json") or {}
        basin_manifests[basin] = _json_scalar_summary(
            record, ["status", "created_utc", "coverage_scope", "input_sha256", "config_sha256"]
        )
    return {
        "comparison": _records(comparison),
        "cross_basin_srri": _records(cross),
        "indicator_diagnostics": _records(diagnostics),
        "event_aggregate": _records(aggregate),
        "execution": execution,
        "validation": {
            "all_passed": validation.get("all_passed"),
            "basins": validation.get("basins"),
        },
        "basin_manifests": basin_manifests,
        "facts": LAYER1_FACTS,
        "coverage": {basin: COVERAGE[basin] for basin in BASINS},
        "coverage_notes": {basin: COVERAGE_NOTE[COVERAGE[basin]] for basin in BASINS},
        "source": "results/corrected/layer1-v2-final/combined",
    }


def layer1_basin(basin: str) -> dict:
    basin = _norm(basin)
    directory = LAYER1 / DIR_NAME.get(basin, basin)
    monthly = _read_csv(directory / "basin_monthly_srri.csv")
    if monthly is None:
        raise FileNotFoundError(f"Layer 1 monthly SRRI is not available for basin: {basin}")
    events = _read_csv(directory / "recovery_event_summary.csv")
    event_tables: dict[str, list[dict]] = {}
    status_counts: list[dict] = []
    if events is not None:
        for indicator in ("ndvi", "lst", "soil_moisture"):
            subset = events[events["indicator"] == indicator]
            if subset.empty:
                continue
            row = {
                "indicator": indicator,
                "events": int(len(subset)),
                "assessable": int(pd.to_numeric(subset["event_assessable"], errors="coerce").fillna(0).sum()),
                "recovered": int(pd.to_numeric(subset["recovery_achieved"], errors="coerce").fillna(0).sum()),
                "recovery_failure": int(pd.to_numeric(subset["recovery_failure"], errors="coerce").fillna(0).sum()),
                "persistent_degradation": int(
                    pd.to_numeric(subset["persistent_degradation"], errors="coerce").fillna(0).sum()
                ),
                "delayed_recovery_failure": int(
                    pd.to_numeric(subset["delayed_recovery_failure"], errors="coerce").fillna(0).sum()
                ),
                "false_recovery": int(pd.to_numeric(subset["false_recovery"], errors="coerce").fillna(0).sum()),
                "max_rdi": _num(pd.to_numeric(subset["max_rdi"], errors="coerce").max()),
            }
            event_tables[indicator] = [row]
        if "event_status" in events.columns:
            status_counts = _records(
                events.groupby(["indicator", "event_status"], dropna=False)
                .size()
                .reset_index(name="events")
            )
    diagnostics = _read_csv(directory / "indicator_diagnostics.csv")
    baselines = _read_csv(directory / "rrm_baselines.csv")
    baseline_summary = []
    if baselines is not None:
        baseline_summary = _records(
            baselines.groupby("indicator")
            .agg(
                baseline_rows=("grid_id", "size"),
                grids=("grid_id", "nunique"),
                n_samples_median=("n_samples", "median"),
                n_samples_min=("n_samples", "min"),
            )
            .reset_index()
        )
    columns = [
        "date",
        "n_grids_total",
        "n_grids_observed",
        "n_grids_with_srri_in_window",
        "srri_mean_in_window",
        "srri_median_in_window",
        "n_recovery_window_grids",
        "n_recovery_failure_grids",
        "n_persistent_degradation_grids",
        "n_events_started",
        "n_events_ended",
    ]
    return {
        "basin": basin,
        "coverage": COVERAGE[basin],
        "coverage_note": COVERAGE_NOTE[COVERAGE[basin]],
        "monthly": _records(monthly.sort_values("date"), columns),
        "events_by_indicator": event_tables,
        "event_status_counts": status_counts,
        "indicator_diagnostics": _records(diagnostics),
        "baseline_summary": baseline_summary,
        "source": str(directory.relative_to(ROOT)),
    }


def stage3_summary() -> dict:
    basin_summary = _read_csv(STAGE3 / "stage3_basin_summary.csv")
    if basin_summary is None:
        raise FileNotFoundError("Stage 3 basin summary is not available")
    keep = [
        "basin", "coverage", "coverage_note", "grids", "grids_complete_features",
        "grids_unknown_srri", "clusters", "silhouette", "curvature_strength",
        "interaction_strength", "extreme_fragility_rate", "srri_in_window_mean",
        "curvature_bootstrap_cv", "curvature_bootstrap_mean",
    ]
    keep = [column for column in keep if column in basin_summary.columns]
    return {
        "basin_summary": _records(basin_summary, keep),
        "cluster_selection": _records(_read_csv(STAGE3 / "cluster_selection.csv")),
        "curvature_metrics": _records(_read_csv(STAGE3 / "curvature_metrics.csv")),
        "curvature_bootstrap": _records(_read_csv(STAGE3 / "curvature_bootstrap.csv")),
        "manifest": _read_json(STAGE3 / "stage3_manifest.json"),
        "source": "results/corrected/stage3-v2-final",
        "notes": [
            "Regimes are KMeans solutions selected by silhouette over k=2..5.",
            "Unknown in-window SRRI stays NaN and is not labelled non-fragile.",
            "Cluster structure is descriptive; it does not establish an ecological mechanism.",
        ],
    }


# ---------------------------------------------------------------------------
# Recovery Memory v1 / v1.1 adjudication.
# ---------------------------------------------------------------------------

def recovery_memory_v1_1() -> dict:
    base = RECOVERY_V1_1
    provenance = _read_json(base / "provenance_manifest.json") or {}
    tables = {
        "within_grid_adjustment": _records(_read_csv(base / "within_grid_adjustment.csv")),
        "within_grid_conditional_logit": _records(_read_csv(base / "within_grid_conditional_logit.csv")),
        "spatial_longitudinal_decomposition": _records(
            _read_csv(base / "spatial_longitudinal_decomposition.csv")
        ),
        "within_grid_model_diagnostics": _records(_read_csv(base / "within_grid_model_diagnostics.csv")),
        "within_grid_covariate_overlap": _records(_read_csv(base / "within_grid_covariate_overlap.csv")),
        "balance_recomputed": _records(_read_csv(base / "balance_recomputed.csv")),
        "within_grid_pair_verification": _records(_read_csv(base / "within_grid_pair_verification.csv")),
        "time_to_recovery_verification": _records(_read_csv(base / "time_to_recovery_verification.csv")),
        "sensitivity_decomposition": _records(_read_csv(base / "sensitivity_decomposition.csv")),
        "naive_pooled_comparison": _records(_read_csv(base / "naive_pooled_comparison.csv")),
        "recovery_ordering_patterns": _records(_read_csv(base / "recovery_ordering_patterns.csv")),
        "basin_pattern_distribution": _records(_read_csv(base / "basin_pattern_distribution.csv")),
        "pattern_d_association": _records(_read_csv(base / "pattern_d_association.csv")),
        "pattern_d_multinomial": _records(_read_csv(base / "pattern_d_multinomial.csv")),
        "all_three_ordering_summary": _records(_read_csv(base / "all_three_ordering_summary.csv")),
        "pattern_denominator_reconciliation": _records(
            _read_csv(base / "pattern_denominator_reconciliation.csv")
        ),
        "ordering_count_reconciliation": _records(_read_csv(base / "ordering_count_reconciliation.csv")),
    }
    documents = []
    for key, filename, title in (
        ("methodology", "methodology.md", "v1.1 methodology"),
        ("results", "results.md", "v1.1 results"),
        ("limitations", "limitations_and_interpretation.md", "v1.1 limitations and interpretation"),
        ("audit", "final_audit.md", "v1.1 final audit"),
    ):
        documents.append({"key": key, "title": title, "available": (base / filename).is_file()})
    return {
        "provenance": provenance,
        "tables": tables,
        "documents": documents,
        "source": "results/research_extensions/recovery_memory/implementation_v1_1",
        "notes": [
            "v1.1 is a read-only adjudication of v1; it does not re-run matching or modify v1.",
            "All estimates are associational. The within-grid result is not a causal effect.",
            "The eight patterns sum to the 13,123 eligible events; the 7,137 all-three events are the all_recovered pattern.",
            "Bootstrap intervals resample exposed grid clusters (2,000 draws, seed 20261211).",
        ],
    }


def provenance() -> dict:
    layer0_manifest = _read_json(LAYER0 / "consolidated-layer0-selected" / "summary_manifest.json") or {}
    layer0_runs = {}
    for basin, directory in LAYER0_SELECTED_RUN.items():
        manifest = _read_json(LAYER0 / directory / "run_manifest.json") or {}
        layer0_runs[basin] = {
            "directory": directory,
            "status": manifest.get("status"),
            "created_utc": manifest.get("created_utc"),
            "run_id": manifest.get("run_id"),
            "config_path": manifest.get("config_path"),
            "config_sha256": manifest.get("config_sha256"),
            "output_hashes": len(manifest.get("output_hashes", {}) or {}),
        }
    layer1_manifest = _read_json(LAYER1 / "combined" / "combined_provenance_manifest.json") or {}
    stage3_manifest = _read_json(STAGE3 / "stage3_manifest.json") or {}
    stage4_manifest = _read_json(STAGE4 / "stage4_manifest.json") or {}
    stage5_manifest = _read_json(STAGE5 / "stage5_manifest.json") or {}
    recovery_v1_manifest = _read_json(RECOVERY / "analysis_manifest.json") or {}
    recovery_v1_1_manifest = _read_json(RECOVERY_V1_1 / "provenance_manifest.json") or {}
    documents = [
        {"stage": "layer1", "key": "methodology", "title": "Layer 1 v2 methodology", "available": (LAYER1 / "combined" / "METHODOLOGY.md").is_file()},
        {"stage": "layer1", "key": "final_report", "title": "Layer 1 v2 final report", "available": (LAYER1 / "combined" / "FINAL_REPORT.md").is_file()},
        {"stage": "layer1", "key": "validation", "title": "Layer 1 v2 validation report", "available": (LAYER1 / "combined" / "validation_report.md").is_file()},
        {"stage": "stage3", "key": "methodology", "title": "Stage 3–5 methodology", "available": (STAGE5 / "METHODOLOGY.md").is_file()},
        {"stage": "stage3", "key": "limitations", "title": "Stage 3–5 limitations", "available": (STAGE5 / "LIMITATIONS.md").is_file()},
        {"stage": "stage3", "key": "results", "title": "Stage 5 results and interpretation", "available": (STAGE5 / "RESULTS_AND_INTERPRETATION.md").is_file()},
        {"stage": "recovery_v1", "key": "methodology", "title": "Recovery Memory v1 methodology", "available": (RECOVERY / "methodology.md").is_file()},
        {"stage": "recovery_v1", "key": "results", "title": "Recovery Memory v1 results", "available": (RECOVERY / "results.md").is_file()},
        {"stage": "recovery_v1", "key": "limitations", "title": "Recovery Memory v1 limitations", "available": (RECOVERY / "limitations_and_assumptions.md").is_file()},
        {"stage": "recovery_v1_1", "key": "methodology", "title": "Recovery Memory v1.1 methodology", "available": (RECOVERY_V1_1 / "methodology.md").is_file()},
        {"stage": "recovery_v1_1", "key": "results", "title": "Recovery Memory v1.1 results", "available": (RECOVERY_V1_1 / "results.md").is_file()},
        {"stage": "recovery_v1_1", "key": "limitations", "title": "Recovery Memory v1.1 limitations", "available": (RECOVERY_V1_1 / "limitations_and_interpretation.md").is_file()},
    ]
    return {
        "datasets": {
            "layer0": {
                "path": "results/corrected/phase5-v1",
                "selected_runs": layer0_runs,
                "summary_manifest": layer0_manifest,
            },
            "layer1": {
                "path": "results/corrected/layer1-v2-final",
                "task": layer1_manifest.get("task"),
                "created_utc": layer1_manifest.get("created_utc"),
                "config_path": layer1_manifest.get("config_path"),
                "methodology": layer1_manifest.get("methodology"),
                "basins": sorted((layer1_manifest.get("basin_manifests") or {}).keys()),
            },
            "stage3": {
                "path": "results/corrected/stage3-v2-final",
                "status": stage3_manifest.get("status"),
                "created_utc": stage3_manifest.get("created_utc"),
                "seed": stage3_manifest.get("seed"),
                "parameters": stage3_manifest.get("parameters"),
                "limitations": stage3_manifest.get("limitations"),
            },
            "stage4": {
                "path": "results/corrected/stage4-v2-final",
                "status": stage4_manifest.get("status"),
                "created_utc": stage4_manifest.get("created_utc"),
            },
            "stage5": {
                "path": "results/corrected/stage5-v2-final",
                "status": stage5_manifest.get("status"),
                "created_utc": stage5_manifest.get("created_utc"),
            },
            "recovery_v1": {
                "path": "results/research_extensions/recovery_memory/implementation_v1",
                "created_utc": recovery_v1_manifest.get("created_utc"),
                "task": recovery_v1_manifest.get("task"),
            },
            "recovery_v1_1": {
                "path": "results/research_extensions/recovery_memory/implementation_v1_1",
                "created_utc": recovery_v1_1_manifest.get("created_utc"),
                "role": recovery_v1_1_manifest.get("role"),
            },
        },
        "documents": documents,
        "exclusions": [
            "AFRI is deferred and is not shown as a headline result.",
            "SSS and cross-basin AUC are not presented as validated headline results.",
            "No value is recomputed, fabricated, imputed, or substituted by the frontend.",
        ],
    }


def provenance_document(stage: str, name: str) -> str:
    allowed = {
        "layer1": {
            "methodology": LAYER1 / "combined" / "METHODOLOGY.md",
            "final_report": LAYER1 / "combined" / "FINAL_REPORT.md",
            "validation": LAYER1 / "combined" / "validation_report.md",
        },
        "stage3": {
            "methodology": STAGE5 / "METHODOLOGY.md",
            "limitations": STAGE5 / "LIMITATIONS.md",
            "results": STAGE5 / "RESULTS_AND_INTERPRETATION.md",
            "reproducibility": STAGE5 / "REPRODUCIBILITY.md",
        },
        "recovery_v1": {
            "methodology": RECOVERY / "methodology.md",
            "results": RECOVERY / "results.md",
            "limitations": RECOVERY / "limitations_and_assumptions.md",
            "data_dictionary": RECOVERY / "data_dictionary.md",
            "audit": RECOVERY / "final_audit.md",
        },
        "recovery_v1_1": {
            "methodology": RECOVERY_V1_1 / "methodology.md",
            "results": RECOVERY_V1_1 / "results.md",
            "limitations": RECOVERY_V1_1 / "limitations_and_interpretation.md",
            "audit": RECOVERY_V1_1 / "final_audit.md",
        },
    }
    if stage not in allowed:
        raise KeyError(f"Unknown provenance stage: {stage}")
    if name not in allowed[stage]:
        raise KeyError(f"Unknown document: {stage}/{name}")
    path = allowed[stage][name]
    if not path.is_file():
        raise FileNotFoundError(f"Document not available: {stage}/{name}")
    return path.read_text(encoding="utf-8")
