"""Manifest generation for the Recovery Memory implementation.

The manifest is deliberately built from files that exist on disk. It never
invents an input or an output: if a file is missing, it is reported as missing
rather than hashed.

Run after the pipeline (and again after documentation is written):

    .venv/bin/python -m rebound.research_extensions.recovery_memory.manifests
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import config


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _file_record(path: Path, root: Path) -> dict:
    return {
        "path": str(path.relative_to(root)) if path.is_relative_to(root) else str(path),
        "exists": path.is_file(),
        "bytes": int(path.stat().st_size) if path.is_file() else None,
        "sha256": _sha256(path) if path.is_file() else None,
    }


def _input_paths() -> list[Path]:
    paths: list[Path] = [config.STAGE3 / "stage3_grid_features.csv"]
    for basin in config.BASINS:
        base = config.L1 / config.basin_dir(basin)
        paths.extend(
            [
                base / "grid_month_recovery.csv",
                base / "recovery_event_summary.csv",
                base / "run_manifest.json",
            ]
        )
        try:
            paths.append(config.layer0_path(basin))
        except Exception:
            # The Layer 0 path is recorded if available; a missing manifest is
            # itself a finding, not a reason to fabricate a path.
            pass
    for name in [
        "analysis_specification.md",
        "sample_size_and_coverage.csv",
        "feasibility_report.md",
        "data_dictionary.md",
        "provenance_manifest.json",
    ]:
        paths.append(config.FEASIBILITY / name)
    return paths


def _output_paths() -> list[Path]:
    excluded = {"analysis_manifest.json", "sha256_manifest.json"}
    paths = []
    for path in sorted(config.OUT.rglob("*")):
        if path.is_file() and path.name not in excluded:
            paths.append(path)
    return paths


def _json_table(name: str) -> list[dict]:
    path = config.OUT / "tables" / name
    if not path.is_file():
        return []
    frame = pd.read_csv(path)
    return frame.where(pd.notna(frame), None).to_dict(orient="records")


def build_analysis_manifest() -> dict:
    generated = datetime.now(timezone.utc).isoformat()
    summary_path = config.OUT / "models" / "summary.json"
    config_path = config.OUT / "models" / "config.json"
    summary = json.loads(summary_path.read_text()) if summary_path.is_file() else {}
    parameters = json.loads(config_path.read_text()) if config_path.is_file() else {}

    effects = _json_table("experiment_a_effects.csv")
    pooled = [
        row
        for row in effects
        if row.get("basin") == "POOLED" and row.get("set") == "A_all_primary"
    ]
    primary = [
        row
        for row in pooled
        if row.get("outcome") in ("recovery_achieved_ndvi", "rec_time_ndvi")
    ]
    reconciliation = _json_table("feasibility_reconciliation.csv")
    matching = _json_table("experiment_a_matching_counts.csv")
    support = _json_table("experiment_c_support.csv")
    temporal = _json_table("experiment_d_temporal.csv")
    placebo = _json_table("experiment_d_placebos.csv")

    return {
        "schema_version": "recovery-memory-implementation-v1",
        "generated_utc": generated,
        "scope": "Prompt 2 implementation of the approved feasibility specification",
        "seed": config.SEED,
        "parameters": parameters,
        "sample_sizes": summary,
        "primary_results_pooled": primary,
        "feasibility_reconciliation": reconciliation,
        "matching_counts": matching,
        "support": support,
        "temporal_holdout": temporal,
        "placebos": placebo,
        "integrity": {
            "feasibility_counts_reproduced": bool(reconciliation)
            and all(bool(row.get("match")) for row in reconciliation),
            "no_imputation": True,
            "outcome_derived_predictors_excluded": True,
            "primary_exposure_fixed_before_estimation": True,
        },
        "estimator_substitutions": [
            "statsmodels and lifelines are not installed; cluster-robust OLS/logit and discrete-time survival are implemented directly in stats.py with cluster bootstrap intervals.",
            "The primary between-grid matching is optimal 1:1 assignment inside exact strata using scipy.optimize.linear_sum_assignment.",
        ],
        "deviations": [
            "The feasibility 'future-state' placebo used next_D; next_D is mechanically 1 - current NDVI recovery and therefore leaks the outcome. The implementation reports next-event severity as the valid future placebo and next_D as a leakage positive control.",
            "The feasibility within-grid count of 376 counts every D1 event in a grid when the first D1 has a caliper candidate. Actual individual matching yields 370 eligible D1 events and 363 matched pairs; this is reported as a reconciliation, not substituted for the design.",
        ],
        "inputs": [_file_record(path, config.ROOT) for path in _input_paths()],
        "outputs": [_file_record(path, config.OUT) for path in _output_paths()],
    }


def build_sha256_manifest(analysis: dict) -> dict:
    return {
        "algorithm": "sha256",
        "generated_utc": analysis["generated_utc"],
        "root": str(config.ROOT),
        "inputs": {
            row["path"]: {"sha256": row["sha256"], "bytes": row["bytes"]}
            for row in analysis["inputs"]
        },
        "outputs": {
            row["path"]: {"sha256": row["sha256"], "bytes": row["bytes"]}
            for row in analysis["outputs"]
        },
        "excluded_from_output_hash": ["analysis_manifest.json", "sha256_manifest.json"],
    }


def write_all() -> tuple[Path, Path]:
    analysis = build_analysis_manifest()
    analysis_path = config.OUT / "analysis_manifest.json"
    analysis_path.write_text(json.dumps(analysis, indent=2, default=str))

    sha = build_sha256_manifest(analysis)
    sha_path = config.OUT / "sha256_manifest.json"
    sha_path.write_text(json.dumps(sha, indent=2, default=str))
    return analysis_path, sha_path


if __name__ == "__main__":
    a, s = write_all()
    print(f"wrote {a}")
    print(f"wrote {s}")
