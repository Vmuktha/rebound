"""Regenerate provenance_manifest.json for the Recovery Memory feasibility extension.

Reads only the immutable corrected outputs. Writes only
``../provenance_manifest.json``. Excludes the manifest itself from the output
hash list to avoid a self-reference.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[4]
OUTDIR = REPO / "results" / "research_extensions" / "recovery_memory"

BASIN_DIRS = [
    ("godavari", "godavari"),
    ("kaveri", "kaveri"),
    ("krishna", "krishna"),
    ("narmada", "narmada"),
    ("sabarmati", "sabarmati"),
    ("mahanadi", "mahanadi-pilot"),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def record(path: Path, role: str, note: str = "") -> dict:
    path = Path(path)
    return {
        "path": str(path.relative_to(REPO)),
        "role": role,
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
        "note": note,
    }


def main() -> None:
    inputs: list[dict] = []
    for basin, dirn in BASIN_DIRS:
        manifest = json.loads(
            (REPO / "results/corrected/layer1-v2-final" / dirn / "run_manifest.json").read_text()
        )
        inputs.append(
            record(
                REPO / manifest["input_path"],
                f"Layer 0 aligned/event panel ({basin})",
                "used for event stress severity max CSI",
            )
        )
        for name, role in [
            ("grid_month_recovery.csv", "Layer 1 grid-month recovery panel"),
            ("recovery_event_summary.csv", "Layer 1 event summary (long: 3 indicators)"),
            ("basin_monthly_srri.csv", "Layer 1 basin monthly SRRI"),
            ("indicator_diagnostics.csv", "Layer 1 indicator diagnostics"),
            ("run_manifest.json", "Layer 1 run manifest / config hashes / seed"),
            ("SCIENTIFIC_CHOICES.md", "Layer 1 scientific choices"),
        ]:
            inputs.append(
                record(REPO / "results/corrected/layer1-v2-final" / dirn / name, f"{role} ({basin})")
            )

    inputs.append(
        record(
            REPO / "results/corrected/stage3-v2-final/stage3_grid_features.csv",
            "Stage 3 grid features",
            "covariates; outcome-derived features flagged in report",
        )
    )
    inputs.append(
        record(
            REPO / "results/corrected/stage4-v2-final/missingness_coverage.csv",
            "Stage 4 coverage",
            "observed grid-month totals",
        )
    )
    inputs.append(
        record(
            REPO / "results/corrected/stage5-v2-final/stage5_basin_comparison.csv",
            "Stage 5 basin comparison",
            "descriptive context",
        )
    )
    for rel, role in [
        ("stage4-v2-final/stage4_manifest.json", "Stage 4 manifest"),
        ("stage5-v2-final/stage5_manifest.json", "Stage 5 manifest"),
    ]:
        path = REPO / "results/corrected" / rel
        if path.exists():
            inputs.append(record(path, role))

    seen: set[str] = set()
    unique_inputs: list[dict] = []
    for item in inputs:
        if item["path"] not in seen:
            seen.add(item["path"])
            unique_inputs.append(item)

    outputs: list[dict] = []
    for path in sorted(OUTDIR.rglob("*")):
        if path.is_file() and path.name != "provenance_manifest.json":
            if path.suffix == ".csv":
                role = "diagnostic table"
            elif path.suffix == ".py":
                role = "reproduction script"
            elif path.suffix == ".json":
                role = "machine-readable summary"
            else:
                role = "documentation"
            outputs.append(record(path, role, str(path.relative_to(OUTDIR))))

    seeds = {}
    for basin, dirn in BASIN_DIRS:
        manifest = json.loads(
            (REPO / "results/corrected/layer1-v2-final" / dirn / "run_manifest.json").read_text()
        )
        seeds[basin] = {
            "seed": manifest.get("random_seed"),
            "config_sha256": manifest.get("config_sha256"),
            "run_id": manifest.get("run_id"),
            "input_sha256": manifest.get("input_sha256"),
        }

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "task": "Prompt 1 feasibility assessment — Recovery Memory & Twin-Drought",
        "status": "feasibility-only; no experiment implemented; no causal claim",
        "repository_root": str(REPO),
        "observation_period": {"first": "2001-01-01", "last": "2020-12-01", "months": 240},
        "basins": [basin for basin, _ in BASIN_DIRS],
        "coverage": {
            "godavari": "available-data",
            "kaveri": "available-data (8 soil-moisture-incomplete grids excluded, not imputed)",
            "krishna": "available-data",
            "narmada": "available-data",
            "sabarmati": "available-data",
            "mahanadi": "limited-AOI pilot (1,102 grids)",
        },
        "policies": {
            "no_imputation": "No missing indicator, baseline, event or outcome was imputed.",
            "no_modification": "All corrected Layer 0/1/Stage 3/4/5 outputs were read-only. No baseline file was modified, deleted, renamed, moved or overwritten.",
            "no_download": "No new dataset or external indicator was downloaded or assumed.",
            "no_commit": "No commit, push or publication was performed.",
            "no_causation": "This feasibility work makes no causal, tipping or irreversibility claim.",
            "derived_fields": "All derived fields were created in-memory by compute_feasibility.py; none were written back to the corrected outputs.",
        },
        "seeds_and_configs": seeds,
        "software": {
            "python": sys.version.split()[0],
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "platform": platform.platform(),
        },
        "inputs": unique_inputs,
        "outputs": outputs,
        "reproduction_command": ".venv/bin/python results/research_extensions/recovery_memory/feasibility_diagnostics/compute_feasibility.py",
        "notes": [
            "grid_id is not globally unique across basins; all joins key by (basin, grid_id).",
            "Layer 1 event summary is long format with exactly three indicator rows per event.",
            "The grid-month panel is complete-case: observation_available==1 implies all three indicators are present.",
            "Composite recovery_failure is near-saturated (96.6-98.8%) and is not used as a primary outcome.",
            "Stage 3 AFRI/lambda_r/srri/failure_frequency are outcome-derived and are not clean pre-event controls.",
            "The provenance_manifest.json file itself is excluded from the outputs hash list to avoid a self-reference.",
        ],
    }
    (OUTDIR / "provenance_manifest.json").write_text(json.dumps(payload, indent=2))
    print(f"inputs={len(unique_inputs)} outputs={len(outputs)}")
    print(f"manifest={(OUTDIR / 'provenance_manifest.json').stat().st_size} bytes")


if __name__ == "__main__":
    main()
