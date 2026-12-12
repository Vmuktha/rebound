"""Execute the approved REBOUND Layer 1 v2 contract in bounded grid batches.

New outputs only. Existing Layer 0, v1, v2 pilot and Godavari reference
directories are never read for writing and are never overwritten.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from rebound.ingestion.gee_csv import sha256_file
from rebound.pipeline.layer1 import (
    _basin_monthly,
    _code_hashes,
    _event_summary,
    _indicator_diagnostics,
    _layer0_input,
    _peak_rss_mb,
    _process_grid,
    _resolve_direction_map,
    _scientific_documentation,
    _software_versions,
    _write_csv,
    _write_text,
    load_config,
    read_layer0_events,
)

BASINS = ("godavari", "kaveri", "krishna", "narmada", "sabarmati", "mahanadi")

# Basin data name -> versioned output directory name. Mahanadi is an explicit
# limited-AOI pilot, so its directory carries the ``-pilot`` suffix while the
# data and manifest basin identity remain ``mahanadi``.
OUTPUT_DIR_NAME = {"mahanadi": "mahanadi-pilot"}

COVERAGE = {
    "godavari": {
        "scope": "all_1384_available_godavari_layer0_grids",
        "note": "All available Layer 0 grids; not independently established complete geographic basin coverage.",
    },
    "kaveri": {
        "scope": "all_3455_available_kaveri_layer0_grids",
        "note": "8 of 3,463 aligned grids have zero soil-moisture observations and no complete cases; they are excluded, not imputed.",
    },
    "krishna": {
        "scope": "all_2508_available_krishna_layer0_grids",
        "note": "All available Layer 0 grids; not independently established complete geographic basin coverage.",
    },
    "narmada": {
        "scope": "all_4544_available_narmada_layer0_grids",
        "note": "All available Layer 0 grids; not independently established complete geographic basin coverage.",
    },
    "sabarmati": {
        "scope": "all_1631_available_sabarmati_layer0_grids",
        "note": "All available Layer 0 grids; not independently established complete geographic basin coverage.",
    },
    "mahanadi": {
        "scope": "limited_aoi_pilot_1102_grids_not_full_basin",
        "note": "Limited-AOI pilot only. Full-basin Mahanadi Layer 0 is unavailable.",
    },
}


def _json_hash(path: Path) -> str:
    return sha256_file(path)


def _batch_dir(output_dir: Path, index: int) -> Path:
    return output_dir / "batches" / f"batch_{index:04d}"


def _compare_frames(left: pd.DataFrame, right: pd.DataFrame) -> bool:
    if list(left.columns) != list(right.columns) or len(left) != len(right):
        return False
    for column in left.columns:
        a = left[column].to_numpy()
        b = right[column].to_numpy()
        if pd.api.types.is_numeric_dtype(left[column]):
            if not np.allclose(
                a.astype(float), b.astype(float), equal_nan=True
            ):
                return False
        else:
            if not np.array_equal(
                left[column].fillna("<NA>").astype(str).to_numpy(),
                right[column].fillna("<NA>").astype(str).to_numpy(),
            ):
                return False
    return True


def process_basin(
    basin: str,
    config_path: Path,
    output_root: Path,
    batch_size: int = 100,
) -> dict:
    output_dir = output_root / OUTPUT_DIR_NAME.get(basin, basin)
    manifest_path = output_dir / "run_manifest.json"
    if manifest_path.exists():
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    config = load_config(config_path)
    indicators = tuple(str(item) for item in config["indicators"])
    parameters = config["parameters"]
    direction_map = _resolve_direction_map(config, indicators)
    events_path, layer0_manifest_path, layer0_record, basin_record = _layer0_input(
        config, config_path, basin
    )
    events = read_layer0_events(events_path, basin)
    input_sha = sha256_file(events_path)
    config_sha = sha256_file(config_path)
    layer0_manifest_sha = sha256_file(layer0_manifest_path)

    first_month = events["date"].min().to_period("M").to_timestamp()
    last_month = events["date"].max().to_period("M").to_timestamp()
    grid_ids = sorted(events["grid_id"].unique().tolist())
    chunks = [grid_ids[i : i + batch_size] for i in range(0, len(grid_ids), batch_size)]

    output_dir.mkdir(parents=True, exist_ok=True)
    batches_root = output_dir / "batches"
    batches_root.mkdir(parents=True, exist_ok=True)

    started = time.perf_counter()
    batch_records = []
    for batch_index, batch_grid_ids in enumerate(chunks, start=1):
        batch_dir = _batch_dir(output_dir, batch_index)
        batch_manifest_path = batch_dir / "batch_manifest.json"
        if batch_manifest_path.exists():
            record = json.loads(batch_manifest_path.read_text(encoding="utf-8"))
            if record.get("status") != "completed":
                raise RuntimeError(
                    f"Incomplete batch manifest: {batch_manifest_path}"
                )
            if record.get("grid_ids") != batch_grid_ids:
                raise RuntimeError(
                    f"Batch grid list mismatch: {batch_manifest_path}"
                )
            for name, relative in record["outputs"].items():
                path = batch_dir / relative
                if not path.exists() or sha256_file(path) != record["output_sha256"][name]:
                    raise RuntimeError(
                        f"Batch output hash mismatch: {path}"
                    )
            batch_records.append(record)
            print(
                f"[{basin}] batch {batch_index}/{len(chunks)} resumed "
                f"({len(batch_grid_ids)} grids)"
            )
            continue

        batch_dir.mkdir(parents=True, exist_ok=False)
        subset = events[events["grid_id"].isin(batch_grid_ids)]
        grid_outputs = []
        baseline_outputs = []
        for grid_id, grid in subset.groupby("grid_id", sort=True):
            processed, baselines = _process_grid(
                grid,
                indicators,
                parameters,
                first=first_month,
                last=last_month,
                direction_map=direction_map,
            )
            grid_outputs.append(processed)
            if not baselines.empty:
                baseline_outputs.append(baselines)
        if not grid_outputs:
            raise RuntimeError(f"No grids processed in batch {batch_index}")

        grid_month = pd.concat(grid_outputs, ignore_index=True)
        grid_month.sort_values(
            ["grid_id", "date"], kind="mergesort", inplace=True
        )
        grid_month.reset_index(drop=True, inplace=True)
        baselines = (
            pd.concat(baseline_outputs, ignore_index=True)
            if baseline_outputs
            else pd.DataFrame()
        )

        grid_hash = _write_csv(
            grid_month, batch_dir / "grid_month_recovery.csv"
        )
        baseline_hash = _write_csv(
            baselines, batch_dir / "rrm_baselines.csv"
        )
        record = {
            "status": "completed",
            "basin": basin,
            "batch_index": batch_index,
            "batch_size": len(batch_grid_ids),
            "grid_ids": batch_grid_ids,
            "row_counts": {
                "grid_month_recovery": int(len(grid_month)),
                "rrm_baselines": int(len(baselines)),
            },
            "outputs": {
                "grid_month_recovery": "grid_month_recovery.csv",
                "rrm_baselines": "rrm_baselines.csv",
            },
            "output_sha256": {
                "grid_month_recovery": grid_hash,
                "rrm_baselines": baseline_hash,
            },
            "config_sha256": config_sha,
            "input_sha256": input_sha,
            "layer0_manifest_sha256": layer0_manifest_sha,
            "rdi_direction_map": direction_map,
            "created_utc": datetime.now(timezone.utc).isoformat(),
        }
        batch_manifest_path.write_text(
            json.dumps(record, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        batch_records.append(record)
        elapsed = time.perf_counter() - started
        print(
            f"[{basin}] batch {batch_index}/{len(chunks)} complete "
            f"({len(batch_grid_ids)} grids, {len(grid_month)} rows, "
            f"{elapsed/60:.1f} min elapsed)"
        )

    # Combine the validated batch outputs without modifying them.
    grid_month = pd.concat(
        [
            pd.read_csv(
                _batch_dir(output_dir, record["batch_index"])
                / "grid_month_recovery.csv",
                low_memory=False,
            )
            for record in batch_records
        ],
        ignore_index=True,
    )
    grid_month.sort_values(
        ["grid_id", "date"], kind="mergesort", inplace=True
    )
    grid_month.reset_index(drop=True, inplace=True)
    baselines = pd.concat(
        [
            pd.read_csv(
                _batch_dir(output_dir, record["batch_index"])
                / "rrm_baselines.csv",
                low_memory=False,
            )
            for record in batch_records
        ],
        ignore_index=True,
    )

    event_summary = _event_summary(grid_month, indicators, parameters)
    diagnostics = _indicator_diagnostics(grid_month, indicators, event_summary)
    basin_monthly = _basin_monthly(grid_month, indicators)

    documentation_path = output_dir / "SCIENTIFIC_CHOICES.md"
    documentation_sha = _write_text(
        _scientific_documentation(
            basin, config, config_sha, input_sha, direction_map
        ),
        documentation_path,
    )

    outputs = {
        "grid_month_recovery": (grid_month, output_dir / "grid_month_recovery.csv"),
        "rrm_baselines": (baselines, output_dir / "rrm_baselines.csv"),
        "recovery_event_summary": (
            event_summary,
            output_dir / "recovery_event_summary.csv",
        ),
        "indicator_diagnostics": (
            diagnostics,
            output_dir / "indicator_diagnostics.csv",
        ),
        "basin_monthly_srri": (
            basin_monthly,
            output_dir / "basin_monthly_srri.csv",
        ),
    }
    output_sha = {
        name: _write_csv(frame, path) for name, (frame, path) in outputs.items()
    }

    # Deterministic checkpoint: re-process the first grid and compare it to
    # the combined final rows. This catches batch-combination drift.
    check_grid_id = grid_ids[0]
    check_processed, _ = _process_grid(
        events[events["grid_id"] == check_grid_id],
        indicators,
        parameters,
        first=first_month,
        last=last_month,
        direction_map=direction_map,
    )
    check_final = grid_month[grid_month["grid_id"] == check_grid_id].reset_index(
        drop=True
    )
    check_processed = check_processed.sort_values("date").reset_index(drop=True)
    checkpoint_matched = _compare_frames(check_processed, check_final)

    coverage = COVERAGE[basin]
    manifest = {
        "task": "layer1-v2-final",
        "run_id": str(config["run_id"]),
        "mode": str(config.get("mode", "corrected-research")),
        "status": "completed-layer1-basin",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "basin": basin,
        "coverage_scope": coverage["scope"],
        "coverage_note": coverage["note"],
        "config_path": str(config_path),
        "config_sha256": config_sha,
        "source_file_sha256": _code_hashes(),
        "layer0_manifest_path": str(layer0_manifest_path),
        "layer0_manifest_sha256": layer0_manifest_sha,
        "layer0_config_sha256": layer0_record.get("config_sha256"),
        "layer0_run_id": layer0_record.get("run_id"),
        "layer0_status": layer0_record.get("status"),
        "input_path": str(events_path),
        "input_sha256": input_sha,
        "software_versions": _software_versions(),
        "random_seed": int(config.get("seed", 42)),
        "effective_configuration": config,
        "parameters": parameters,
        "rdi_direction_map": direction_map,
        "persistent_degradation_direction_convention": {
            indicator: (
                "higher_is_stress: adverse slope is positive"
                if direction == "higher_is_stress"
                else (
                    "lower_is_stress: adverse slope is negative"
                    if direction == "lower_is_stress"
                    else "symmetric legacy: adverse slope is negative"
                )
            )
            for indicator, direction in direction_map.items()
        },
        "baseline_configuration": {
            "method": "per-calendar-month median/IQR",
            "gamma": parameters.get("rrm_gamma"),
            "min_samples": parameters.get("baseline_min_samples"),
            "min_width": 0.05,
            "sample_rule": "stable non-stress, non-recovery observations",
        },
        "missingness_policy": {
            "srri": parameters.get("srri_missing_policy"),
            "rdi": "NaN outside recovery window, missing observations, or unknown baseline",
            "imputation": "none",
        },
        "execution_scope": {
            "basin": basin,
            "grids": len(grid_ids),
            "batches": len(chunks),
            "batch_size": batch_size,
            "calendar": "basin-wide union months",
            "layer0_input": str(events_path),
        },
        "batch_count": len(batch_records),
        "batch_size": batch_size,
        "batches": [
            {
                "batch_index": record["batch_index"],
                "grids": record["batch_size"],
                "row_counts": record["row_counts"],
                "output_sha256": record["output_sha256"],
            }
            for record in batch_records
        ],
        "checkpoint_comparison": {
            "grid_id": check_grid_id,
            "rows": int(len(check_final)),
            "matched": bool(checkpoint_matched),
        },
        "documentation": "SCIENTIFIC_CHOICES.md",
        "documentation_sha256": documentation_sha,
        "outputs": {name: path.name for name, (_, path) in outputs.items()},
        "output_sha256": output_sha,
        "row_counts": {
            name: int(len(frame)) for name, (frame, _) in outputs.items()
        },
        "counts": {
            "grids": int(grid_month["grid_id"].nunique()),
            "grid_months": int(len(grid_month)),
            "observed_grid_months": int(grid_month["observation_available"].sum()),
            "baseline_rows": int(len(baselines)),
            "events": int(len(event_summary)),
            "basin_months": int(len(basin_monthly)),
        },
        "date_range": {
            "first": str(first_month.date()),
            "last": str(last_month.date()),
            "months": int(len(pd.date_range(first_month, last_month, freq="MS"))),
        },
        "memory": {"peak_rss_mb": float(_peak_rss_mb())},
        "runtime_seconds": float(time.perf_counter() - started),
        "downstream_not_run": [
            "curvature",
            "afri",
            "ml_validation",
            "stability",
            "intervention",
            "spi_validation",
            "frontend_expansion",
        ],
    }
    if not checkpoint_matched:
        raise RuntimeError(
            f"Checkpoint comparison failed for {basin}/{check_grid_id}"
        )
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    manifest["manifest_sha256"] = sha256_file(manifest_path)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/layer1_v2.json")
    parser.add_argument(
        "--output-root", default="results/corrected/layer1-v2-final"
    )
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument(
        "--basin",
        action="append",
        choices=BASINS,
        help="Restrict execution to one or more basins",
    )
    args = parser.parse_args()
    basins = tuple(args.basin) if args.basin else BASINS
    config_path = Path(args.config)
    output_root = Path(args.output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    for basin in basins:
        manifest = process_basin(
            basin,
            config_path,
            output_root,
            batch_size=args.batch_size,
        )
        print(
            f"[{basin}] complete: grids={manifest['counts']['grids']} "
            f"grid_months={manifest['counts']['grid_months']} "
            f"batches={manifest['batch_count']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
