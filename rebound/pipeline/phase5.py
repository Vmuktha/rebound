"""Phase 5: reproducible canonical alignment and scientifically supported Layer 0.

This module intentionally stops before Layer 1. The approved evidence does not
select a canonical recovery-reference, RDI reset, failure, or validation-label
definition. A successful run therefore reports those layers as blocked instead
of manufacturing downstream outputs.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from rebound.ingestion.gee_csv import sha256_file


CANONICAL_COLUMNS = ("date", "lat", "lon", "grid_id")


class PipelineContractError(ValueError):
    """Raised for an input/output contract violation before scientific output."""


@dataclass
class BasinResult:
    basin: str
    union_rows: int
    complete_case_rows: int
    incomplete_rows: int
    grid_ids: int
    aligned_path: str
    layer0_path: str
    events_path: str
    coverage_path: str


def load_config(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _canonical_path(input_root: Path, basin: str, indicator: str) -> Path:
    tokens = {"rainfall": "chirps", "ndvi": "ndvi", "lst": "lst", "soil_moisture": "soil_moisture"}
    path = input_root / basin / f"{basin}_monthly_{tokens[indicator]}_grid_canonical.csv"
    if not path.is_file():
        raise PipelineContractError(f"Canonical input missing: {path}")
    return path


def _read_indicator(path: Path, *, basin: str, indicator: str) -> pd.DataFrame:
    frame = pd.read_csv(path, parse_dates=["date"])
    expected = set(CANONICAL_COLUMNS) | {indicator}
    missing = sorted(expected - set(frame.columns))
    if missing:
        raise PipelineContractError(f"{path.name} missing columns: {', '.join(missing)}")
    frame = frame[list(CANONICAL_COLUMNS) + [indicator]].copy()
    frame.insert(0, "basin", basin)
    if frame["date"].isna().any() or frame["grid_id"].isna().any():
        raise PipelineContractError(f"{path.name} has missing alignment keys")
    keys = ["basin", "grid_id", "date"]
    if frame.duplicated(keys).any():
        raise PipelineContractError(f"{path.name} has duplicate basin/grid/date observations")
    return frame


def align_basin(
    input_root: Path, basin: str, indicators: Iterable[str]
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, str]]:
    """Outer-align indicators on keys and retain every source observation.

    Conflicting latitude/longitude metadata for the same key is a hard error;
    rows absent from a particular indicator remain visible as missing values.
    """
    inputs: dict[str, str] = {}
    merged: pd.DataFrame | None = None
    keys = ["basin", "grid_id", "date"]
    for indicator in indicators:
        path = _canonical_path(input_root, basin, indicator)
        inputs[indicator] = sha256_file(path)
        current = _read_indicator(path, basin=basin, indicator=indicator)
        if merged is None:
            merged = current
            continue
        metadata = current[keys + ["lat", "lon", indicator]]
        merged = merged.merge(metadata, on=keys, how="outer", suffixes=("", "_incoming"), validate="one_to_one")
        for coordinate in ("lat", "lon"):
            incoming = f"{coordinate}_incoming"
            conflict = merged[coordinate].notna() & merged[incoming].notna() & ~np.isclose(
                merged[coordinate], merged[incoming], rtol=0, atol=1e-10
            )
            if conflict.any():
                raise PipelineContractError(f"{basin}: incompatible {coordinate} for aligned key")
            merged[coordinate] = merged[coordinate].combine_first(merged[incoming])
            merged.drop(columns=incoming, inplace=True)
    assert merged is not None
    indicators = list(indicators)
    merged.sort_values(keys, inplace=True, kind="mergesort")
    merged.reset_index(drop=True, inplace=True)
    merged["complete_case"] = merged[indicators].notna().all(axis=1)
    coverage = (
        merged.groupby("grid_id", as_index=False)
        .agg(
            observations=("date", "size"),
            complete_case_observations=("complete_case", "sum"),
            rainfall_missing=("rainfall", lambda column: int(column.isna().sum())),
            ndvi_missing=("ndvi", lambda column: int(column.isna().sum())),
            lst_missing=("lst", lambda column: int(column.isna().sum())),
            soil_moisture_missing=("soil_moisture", lambda column: int(column.isna().sum())),
        )
    )
    coverage.insert(0, "basin", basin)
    coverage["complete_case_fraction"] = coverage["complete_case_observations"] / coverage["observations"]
    return merged, coverage, inputs


def calculate_layer0(aligned: pd.DataFrame, config: Mapping[str, object]) -> pd.DataFrame:
    """Calculate per-grid seasonal z-scores and CSI only for complete observations."""
    layer0_config = config["layer0"]
    directions = layer0_config["directions"]
    threshold = float(layer0_config["stress_threshold"])
    indicators = list(config["indicators"])
    result = aligned.loc[aligned["complete_case"]].copy()
    if result.empty:
        raise PipelineContractError("No complete four-indicator grid/month observations")
    result["month"] = result["date"].dt.month
    for indicator in indicators:
        grouped = result.groupby(["grid_id", "month"])[indicator]
        mean = grouped.transform("mean")
        std = grouped.transform("std")
        result[f"z_{indicator}"] = (result[indicator] - mean) / (std + 1e-6)
        result[f"z_{indicator}_aligned"] = float(directions[indicator]) * result[f"z_{indicator}"]
    aligned_z = [f"z_{indicator}_aligned" for indicator in indicators]
    result["CSI"] = result[aligned_z].mean(axis=1)
    result["stress_state"] = (result["CSI"] > threshold).astype(int)
    return result


def apply_corrected_event_boundaries(
    layer0: pd.DataFrame, *, offset_months: int, recovery_months: int
) -> pd.DataFrame:
    """Apply calendar-consecutive stress offset and recovery-window boundaries.

    The paper specifies consecutive months. Unlike the historical row-based
    helper, a missing complete-case month resets event continuity rather than
    silently treating two non-adjacent observations as consecutive. This
    affects only the corrected Phase 5 event output.
    """
    required = {"grid_id", "date", "stress_state"}
    if missing := sorted(required - set(layer0.columns)):
        raise PipelineContractError(f"Layer 0 event inputs missing: {', '.join(missing)}")
    result = layer0.sort_values(["grid_id", "date"], kind="mergesort").reset_index(drop=True).copy()
    grid_ids = result["grid_id"].to_numpy()
    month_numbers = result["date"].to_numpy(dtype="datetime64[M]").astype("int64")
    stress_values = result["stress_state"].to_numpy(dtype=int)
    starts = np.zeros(len(result), dtype=int)
    ends = np.zeros(len(result), dtype=int)
    recovery = np.zeros(len(result), dtype=int)
    elapsed = np.full(len(result), np.nan)
    boundaries = np.r_[0, np.flatnonzero(grid_ids[1:] != grid_ids[:-1]) + 1, len(result)]
    for begin, finish in zip(boundaries[:-1], boundaries[1:]):
        months = month_numbers[begin:finish]
        stress = stress_values[begin:finish]
        in_stress = False
        clear_run = 0
        last_end_month: int | None = None
        previous_month: int | None = None
        for relative_position, (month, stressed) in enumerate(zip(months, stress)):
            position = begin + relative_position
            contiguous = previous_month is not None and month - previous_month == 1
            if not contiguous:
                in_stress = False
                clear_run = 0
                last_end_month = None
            if stressed:
                if not in_stress:
                    starts[position] = 1
                in_stress = True
                clear_run = 0
                last_end_month = None
            elif in_stress:
                clear_run += 1
                if clear_run == offset_months:
                    ends[position] = 1
                    in_stress = False
                    clear_run = 0
                    last_end_month = month
            if last_end_month is not None:
                delta = month - last_end_month
                elapsed[position] = delta
                if 0 < delta <= recovery_months and not stressed:
                    recovery[position] = 1
            previous_month = month
    result["stress_start"] = starts
    result["stress_end"] = ends
    result["recovery_window"] = recovery
    result["months_since_stress_end"] = elapsed
    return result


def _write_csv(frame: pd.DataFrame, path: Path) -> str:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return sha256_file(path)


def _software_versions() -> dict[str, str]:
    versions = {"python": sys.version.split()[0], "platform": platform.platform(), "pandas": pd.__version__, "numpy": np.__version__}
    try:
        import sklearn
        versions["scikit-learn"] = sklearn.__version__
    except ImportError:
        versions["scikit-learn"] = "not-installed"
    return versions


def run_phase5_layer0(*, config_path: Path, output_dir: Path, basins: Iterable[str] | None = None) -> dict[str, object]:
    """Run alignment + Layer 0 in a fresh directory; never overwrite results."""
    if output_dir.exists():
        raise FileExistsError(f"Refusing to reuse output directory: {output_dir}")
    config = load_config(config_path)
    selected_basins = list(basins or config["basins"])
    unknown = sorted(set(selected_basins) - set(config["basins"]))
    if unknown:
        raise PipelineContractError(f"Unknown configured basin(s): {', '.join(unknown)}")
    input_root = Path(config["input_root"])
    if not input_root.is_absolute():
        input_root = config_path.parent.parent / input_root
    if not input_root.is_dir():
        raise PipelineContractError(f"Canonical input root unavailable: {input_root}")

    # Do all input validation before making the output root.
    validated = [(basin, align_basin(input_root, basin, config["indicators"])) for basin in selected_basins]
    output_dir.mkdir(parents=True, exist_ok=False)
    basin_results: list[BasinResult] = []
    input_hashes: dict[str, dict[str, str]] = {}
    output_hashes: dict[str, str] = {}
    for basin, (aligned, coverage, hashes) in validated:
        input_hashes[basin] = hashes
        layer0 = calculate_layer0(aligned, config)
        events = apply_corrected_event_boundaries(
            layer0,
            offset_months=int(config["events"]["stress_offset_months"]),
            recovery_months=int(config["events"]["recovery_window_months"]),
        )
        basin_dir = output_dir / basin
        aligned_path = basin_dir / "aligned_grid_month.csv"
        layer0_path = basin_dir / "layer0_stress.csv"
        events_path = basin_dir / "layer0_stress_events.csv"
        coverage_path = basin_dir / "alignment_coverage_by_grid.csv"
        for path, frame in ((aligned_path, aligned), (layer0_path, layer0), (events_path, events), (coverage_path, coverage)):
            output_hashes[str(path.relative_to(output_dir))] = _write_csv(frame, path)
        basin_results.append(BasinResult(
            basin=basin, union_rows=len(aligned), complete_case_rows=int(aligned["complete_case"].sum()),
            incomplete_rows=int((~aligned["complete_case"]).sum()), grid_ids=int(aligned["grid_id"].nunique()),
            aligned_path=str(aligned_path.relative_to(output_dir)), layer0_path=str(layer0_path.relative_to(output_dir)),
            events_path=str(events_path.relative_to(output_dir)), coverage_path=str(coverage_path.relative_to(output_dir)),
        ))
    run = {
        "run_id": config["run_id"], "status": "partial-success-layer0-only",
        "created_utc": datetime.now(timezone.utc).isoformat(), "config_path": str(config_path),
        "config_sha256": sha256_file(config_path), "input_root": str(input_root), "input_hashes": input_hashes,
        "software_versions": _software_versions(), "random_seed": config["seed"],
        "basins": [asdict(result) for result in basin_results], "output_hashes": output_hashes,
        "blocked_layers": config["blocked_layers"],
        "blocked_reason": "Scientific decision records do not select a canonical Layer 1/RDI/failure method or independent downstream targets/labels.",
    }
    manifest_path = output_dir / "run_manifest.json"
    manifest_path.write_text(json.dumps(run, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    run["manifest_sha256"] = sha256_file(manifest_path)
    return run
