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
LAYER1 = ROOT / "results" / "corrected" / "layer1-v2-final"
STAGE3 = ROOT / "results" / "corrected" / "stage3-v2-final"
STAGE4 = ROOT / "results" / "corrected" / "stage4-v2-final"
STAGE5 = ROOT / "results" / "corrected" / "stage5-v2-final"
RECOVERY = ROOT / "results" / "research_extensions" / "recovery_memory" / "implementation_v1"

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
        "layer1": (LAYER1 / "combined" / "combined_provenance_manifest.json").is_file(),
        "stage3": (STAGE3 / "stage3_manifest.json").is_file(),
        "stage4": (STAGE4 / "stage4_manifest.json").is_file(),
        "stage5": (STAGE5 / "stage5_manifest.json").is_file(),
        "recovery_memory": (RECOVERY / "models" / "summary.json").is_file(),
    }


def health() -> dict:
    stages = available_stages()
    return {
        "status": "ok" if stages["stage3"] else "degraded",
        "service": "rebound-api",
        "stages": stages,
        "data_root": str(ROOT),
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
