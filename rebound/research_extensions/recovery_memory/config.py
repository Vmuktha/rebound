"""Configuration for the REBOUND Recovery Memory & Twin-Drought extension.

Every threshold in this module is copied from the authoritative feasibility
package (``results/research_extensions/recovery_memory/``). Do not change a
value here without updating ``analysis_specification.md`` first.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

L1 = ROOT / "results" / "corrected" / "layer1-v2-final"
STAGE3 = ROOT / "results" / "corrected" / "stage3-v2-final"
FEASIBILITY = ROOT / "results" / "research_extensions" / "recovery_memory"
OUT = FEASIBILITY / "implementation_v1"

BASINS = (
    "godavari",
    "kaveri",
    "krishna",
    "narmada",
    "sabarmati",
    "mahanadi",
)

# The Layer 1 directory for Mahanadi is named ``mahanadi-pilot``.
DIR_NAME = {"mahanadi": "mahanadi-pilot"}

COVERAGE = {
    "godavari": "available-data",
    "kaveri": "available-data (8 soil-moisture-incomplete grids excluded, not imputed)",
    "krishna": "available-data",
    "narmada": "available-data",
    "sabarmati": "available-data",
    "mahanadi": "limited-AOI pilot (1,102 grids); not full-basin coverage",
}

INDICATORS = (
    ("ndvi", "ndvi"),
    ("lst", "lst"),
    ("soil_moisture", "sm"),
)
SHORT = ("ndvi", "lst", "sm")

# Pre-specified design parameters (feasibility analysis_specification.md).
SEED = 20261210
CALIPER_SD = 0.25
MATCH_RATIO = 1
SENSITIVITY_CALIPER_SD = 0.50
SENSITIVITY_RATIO = 3
BOOTSTRAP = 2000
PERMUTATIONS = 200
MIN_PRE_MONTHS = 6
MIN_POST_MONTHS = 3
SPLIT_YEAR = 2012
TAU_R = 6
ALPHA = 0.05
BALANCE_TARGET = 0.10

# Outcome hierarchy fixed before looking at results.
PRIMARY_OUTCOME = "recovery_achieved_ndvi"
SECONDARY_OUTCOMES = (
    "recovery_achieved_lst",
    "recovery_achieved_sm",
    "max_srri",
    "persistent_degradation_ndvi",
    "persistent_degradation_lst",
    "persistent_degradation_sm",
)


def basin_dir(basin: str) -> str:
    return DIR_NAME.get(basin, basin)


def layer0_path(basin: str) -> Path:
    """Return the Layer 0 stress-events path recorded in the Layer 1 manifest."""
    import json

    manifest = json.loads((L1 / basin_dir(basin) / "run_manifest.json").read_text())
    return ROOT / manifest["input_path"]
