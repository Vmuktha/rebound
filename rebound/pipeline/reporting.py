"""Traceable summaries and figures for completed Phase 5 supported outputs."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from rebound.ingestion.gee_csv import sha256_file


def summarize_layer0_runs(
    run_root: Path, output_dir: Path, manifests: list[Path] | None = None
) -> dict[str, object]:
    """Summarize explicitly selected completed Layer 0 manifests without recomputation."""
    if output_dir.exists():
        raise FileExistsError(f"Refusing to reuse output directory: {output_dir}")
    manifests = manifests or sorted(run_root.glob("*-layer0*/run_manifest.json"))
    completed = []
    for manifest in manifests:
        record = json.loads(manifest.read_text(encoding="utf-8"))
        if record.get("status") != "partial-success-layer0-only" or len(record.get("basins", [])) != 1:
            continue
        basin_record = record["basins"][0]
        events_path = manifest.parent / basin_record["events_path"]
        if not events_path.is_file():
            continue
        totals = {"stress_observations": 0, "event_starts": 0, "event_ends": 0, "recovery_window_observations": 0, "rows": 0}
        for chunk in pd.read_csv(events_path, usecols=["stress_state", "stress_start", "stress_end", "recovery_window"], chunksize=100_000):
            totals["rows"] += len(chunk)
            totals["stress_observations"] += int(chunk["stress_state"].sum())
            totals["event_starts"] += int(chunk["stress_start"].sum())
            totals["event_ends"] += int(chunk["stress_end"].sum())
            totals["recovery_window_observations"] += int(chunk["recovery_window"].sum())
        completed.append({
            "basin": basin_record["basin"],
            "union_rows": basin_record["union_rows"],
            "complete_case_rows": basin_record["complete_case_rows"],
            "incomplete_rows": basin_record["incomplete_rows"],
            "grid_ids": basin_record["grid_ids"],
            **totals,
            "complete_case_fraction": basin_record["complete_case_rows"] / basin_record["union_rows"],
            "stress_fraction_complete_cases": totals["stress_observations"] / totals["rows"],
            "source_manifest": str(manifest.relative_to(run_root)) if manifest.is_relative_to(run_root) else str(manifest),
            "source_manifest_sha256": sha256_file(manifest),
        })
    if not completed:
        raise ValueError("No completed Phase 5 Layer 0 manifests found")
    summary = pd.DataFrame(completed).sort_values("basin").reset_index(drop=True)
    if summary["basin"].duplicated().any():
        raise ValueError("More than one completed Layer 0 manifest found for a basin; choose a run explicitly")
    output_dir.mkdir(parents=True, exist_ok=False)
    table = output_dir / "six_basin_layer0_summary.csv"
    summary.to_csv(table, index=False)
    figure = output_dir / "six_basin_layer0_stress_fraction.png"
    figure_object, axis = plt.subplots(figsize=(9, 5))
    axis.bar(summary["basin"], summary["stress_fraction_complete_cases"], color="#2e6f95")
    axis.set_ylabel("Stress fraction among complete four-indicator observations")
    axis.set_xlabel("Basin")
    axis.set_title("REBOUND Phase 5 corrected Layer 0: CSI > 1.0")
    axis.text(
        0.5, -0.23,
        "Source: phase5-v1 canonical GEE alignment; incomplete observations are excluded from CSI and reported separately.",
        transform=axis.transAxes, ha="center", va="top", fontsize=8,
    )
    figure_object.tight_layout()
    figure_object.savefig(figure, dpi=180, bbox_inches="tight")
    plt.close(figure_object)
    result = {
        "status": "completed-layer0-summary-only",
        "basins": summary["basin"].tolist(),
        "summary_path": str(table.relative_to(run_root)),
        "figure_path": str(figure.relative_to(run_root)),
        "summary_sha256": sha256_file(table),
        "figure_sha256": sha256_file(figure),
        "unavailable_metrics": ["rdi", "srri", "curvature", "afri", "ml_validation", "stability", "intervention", "spi_validation"],
    }
    manifest = output_dir / "summary_manifest.json"
    manifest.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    result["manifest_sha256"] = sha256_file(manifest)
    return result
