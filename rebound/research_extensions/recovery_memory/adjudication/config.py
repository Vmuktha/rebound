"""Configuration for the v1.1 scientific adjudication.

All design constants are inherited from the feasibility package and
implementation_v1. This module does not select new thresholds, outcomes or
splits.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
FEASIBILITY = ROOT / "results" / "research_extensions" / "recovery_memory"
V1 = FEASIBILITY / "implementation_v1"
OUT = FEASIBILITY / "implementation_v1_1"

BASINS = (
    "godavari",
    "kaveri",
    "krishna",
    "narmada",
    "sabarmati",
    "mahanadi",
)

SEED = 20261211
BOOTSTRAP = 2000

BASIN_LABEL = {
    "godavari": "Godavari",
    "kaveri": "Kaveri",
    "krishna": "Krishna",
    "narmada": "Narmada",
    "sabarmati": "Sabarmati",
    "mahanadi": "Mahanadi (pilot)",
    "POOLED": "Pooled",
}

# Frozen v1 analysis sets. Labels are copied from v1, not redefined.
WITHIN_SET = "A1_within_primary"
BETWEEN_SET = "A2_between_primary"
ALL_PAIRS_SET = "A_all_primary"
SENSITIVITY_SETS = (
    "A2_sens_caliper_0.50",
    "A2_sens_1to3_replacement",
)
ALL_SETS = (
    WITHIN_SET,
    BETWEEN_SET,
    ALL_PAIRS_SET,
    *SENSITIVITY_SETS,
)

SET_ROLE = {
    WITHIN_SET: "within-grid primary",
    BETWEEN_SET: "between-grid primary",
    ALL_PAIRS_SET: "preferred all-pairs (within when available, otherwise between)",
    "A2_sens_caliper_0.50": "between-grid sensitivity, 0.50 SD caliper",
    "A2_sens_1to3_replacement": "between-grid sensitivity, 1:3 with replacement",
}

SET_ESTIMAND = {
    WITHIN_SET: "same-grid twin droughts; grid-invariant confounders absorbed by pair fixed effects",
    BETWEEN_SET: "same-basin different-grid twin droughts; compares distinct locations",
    ALL_PAIRS_SET: "one pair per exposed event; mixture of within- and between-grid pairs",
    "A2_sens_caliper_0.50": "same-basin different-grid twin droughts; wider severity caliper",
    "A2_sens_1to3_replacement": "same-basin different-grid twin droughts; repeated controls",
}

# The four nested within-grid adjustment models. Model 1 contains the
# current-event and calendar terms named in the original specification; S_z
# and month_start were in the pre-specified balance table and precede the
# current recovery window. Model 2 adds the inter-event gap. Model 3 adds
# pre-event observation coverage only.
#
# Pre-event aligned indicator means are NOT added: the 12-month pre-window can
# start after the preceding event, so those means may lie on the inherited-state
# pathway. They are documented as unsuitable adjustment variables here.
MODELS = (
    (
        "Model 0",
        "Unadjusted matched comparison",
        (),
    ),
    (
        "Model 1",
        "Current-event and calendar adjustment",
        ("stress_duration_months", "year", "S_z", "month_start"),
    ),
    (
        "Model 2",
        "Model 1 + inter-event gap (estimand caveat)",
        ("stress_duration_months", "year", "S_z", "month_start", "gap_months"),
    ),
    (
        "Model 3",
        "Model 2 + pre-event observation coverage",
        ("stress_duration_months", "year", "S_z", "month_start", "gap_months", "pre12_obs"),
    ),
)

OUTCOME = "recovery_achieved_ndvi"
PRIMARY_EFFECT = "risk difference (exposed - control)"
CLUSTER = "exposed_grid_key"

PATTERNS = (
    ("all_recovered", (1, 1, 1)),
    ("none_recovered", (0, 0, 0)),
    ("ndvi_only", (1, 0, 0)),
    ("lst_only", (0, 1, 0)),
    ("sm_only", (0, 0, 1)),
    ("ndvi_lst", (1, 1, 0)),
    ("ndvi_sm", (1, 0, 1)),
    ("lst_sm", (0, 1, 1)),
)

PATTERN_LABEL = {
    "all_recovered": "All three recovered",
    "none_recovered": "No indicator recovered",
    "ndvi_only": "NDVI only (vegetation-only)",
    "lst_only": "LST only (thermal-only)",
    "sm_only": "Soil moisture only",
    "ndvi_lst": "NDVI + LST (no soil moisture)",
    "ndvi_sm": "NDVI + soil moisture (no LST)",
    "lst_sm": "LST + soil moisture (no NDVI)",
}

BALANCE_COVARIATES = (
    "S_z",
    "stress_duration_months",
    "gap_months",
    "pre12_obs",
    "month_start",
    "year",
    "lat",
    "lon",
)
