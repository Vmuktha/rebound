"""Provenance and SHA-256 manifests for the v1.1 adjudication."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import config


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _record(path: Path, root: Path) -> dict:
    return {
        "path": str(path.relative_to(root)) if path.is_relative_to(root) else str(path),
        "exists": path.is_file(),
        "bytes": int(path.stat().st_size) if path.is_file() else None,
        "sha256": sha256(path) if path.is_file() else None,
    }


def _inputs() -> list[Path]:
    paths = [
        config.V1 / "sha256_manifest.json",
        config.V1 / "analysis_manifest.json",
        config.V1 / "datasets" / "event_history.parquet",
        config.V1 / "datasets" / "matched_pairs.parquet",
        config.V1 / "datasets" / "recovery_outcomes.parquet",
        config.V1 / "tables" / "experiment_a_effects.csv",
        config.V1 / "tables" / "experiment_a_balance.csv",
        config.V1 / "tables" / "experiment_a_matching_counts.csv",
        config.V1 / "tables" / "experiment_b_patterns.csv",
        config.V1 / "models" / "summary.json",
        config.FEASIBILITY / "analysis_specification.md",
        config.FEASIBILITY / "sample_size_and_coverage.csv",
        config.FEASIBILITY / "feasibility_report.md",
        config.ROOT / "rebound" / "research_extensions" / "recovery_memory" / "config.py",
    ]
    package = Path(__file__).resolve().parent
    paths.extend(sorted(package.glob("*.py")))
    return paths


def _outputs() -> list[Path]:
    excluded = {"provenance_manifest.json", "sha256_manifest.json"}
    return [
        path
        for path in sorted(config.OUT.rglob("*"))
        if path.is_file() and path.name not in excluded
    ]


def build_all() -> None:
    config.OUT.mkdir(parents=True, exist_ok=True)
    inputs = _inputs()
    outputs = _outputs()
    input_records = [_record(path, config.ROOT) for path in inputs]
    output_records = [_record(path, config.OUT) for path in outputs]
    generated = datetime.now(timezone.utc).isoformat()
    provenance = {
        "generated_utc": generated,
        "extension": "implementation_v1_1",
        "parent": str(config.V1.relative_to(config.ROOT)),
        "purpose": "Scientific adjudication of within-grid adjustment and multi-indicator recovery asymmetry.",
        "immutable_parent": {
            "manifest": str((config.V1 / "sha256_manifest.json").relative_to(config.ROOT)),
            "verified_by_pipeline": True,
            "policy": "implementation_v1 is read-only; no file under it is written or renamed.",
        },
        "design_constants": {
            "seed": config.SEED,
            "bootstrap_draws": config.BOOTSTRAP,
            "outcome": config.OUTCOME,
            "primary_effect": config.PRIMARY_EFFECT,
            "cluster": config.CLUSTER,
            "models": [
                {"name": name, "label": label, "covariates": list(covs)}
                for name, label, covs in config.MODELS
            ],
            "within_set": config.WITHIN_SET,
            "between_set": config.BETWEEN_SET,
            "all_pairs_set": config.ALL_PAIRS_SET,
            "sensitivity_sets": list(config.SENSITIVITY_SETS),
            "pattern_reference": "all_recovered",
        },
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "numpy": np.__version__,
        },
        "inputs": input_records,
        "outputs": output_records,
        "notes": [
            "All inputs are frozen v1, feasibility, or source files; no external data were downloaded.",
            "Output hashes cover every generated file except the two manifests themselves.",
            "The eight-pattern denominator is 13,123 eligible events; 7,137 is the all_recovered subset.",
            "v1 multinomial ORs were not identified; identified contrasts are recomputed in v1.1.",
        ],
    }
    (config.OUT / "provenance_manifest.json").write_text(
        json.dumps(provenance, indent=2, default=str)
    )
    shas = {
        "generated_utc": generated,
        "extension": "implementation_v1_1",
        "algorithm": "sha256",
        "inputs": {
            record["path"]: record for record in input_records
        },
        "outputs": {
            record["path"]: record for record in output_records
        },
    }
    (config.OUT / "sha256_manifest.json").write_text(
        json.dumps(shas, indent=2, default=str)
    )
    print(
        f"wrote provenance_manifest.json and sha256_manifest.json: "
        f"{len(inputs)} inputs, {len(outputs)} outputs"
    )
