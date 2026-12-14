"""REBOUND overview: what the system is, what is available, and how to read it."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

import ui_common as ui

health = ui.require_health(required=("layer0", "layer1", "stage3"))
stages = health.get("stages", {})

st.title("REBOUND")
st.markdown(
    "**Recovery dynamics and fragility across six Indian river basins.** "
    "A read-only research frontend for stress detection, direction-aware recovery "
    "diagnostics, fragility regimes, and the Recovery Memory matched-event extension."
)

status_columns = st.columns(5)
status_items = [
    ("Layer 0", "layer0", "stress detection"),
    ("Layer 1", "layer1", "RDI · SRRI · failure"),
    ("Stage 3", "stage3", "regimes · curvature"),
    ("Recovery v1", "recovery_memory", "matched twin droughts"),
    ("Recovery v1.1", "recovery_memory_v1_1", "adjudication"),
]
for column, (label, key, subtitle) in zip(status_columns, status_items):
    available = bool(stages.get(key))
    column.metric(label, "available" if available else "unavailable")
    column.caption(subtitle)

st.divider()

layer0 = ui.api_get("/api/layer0")
layer1 = ui.api_get("/api/layer1")
stage3 = ui.api_get("/api/stage3")
rm_v1 = ui.api_get("/api/recovery-memory/v1")
rm_v1_1 = ui.api_get("/api/recovery-memory/v1_1")

st.subheader("The research corpus at a glance")
metric_columns = st.columns(5)

grid_count = None
event_count = None
if not ui.is_error(layer0):
    summary = pd.DataFrame(layer0.get("per_basin", []))
    if not summary.empty:
        grid_count = int(pd.to_numeric(summary["grid_ids"], errors="coerce").sum())
        event_count = int(pd.to_numeric(summary["event_starts"], errors="coerce").sum())
metric_columns[0].metric("Layer 0 grids", ui.fmt_int(grid_count))
metric_columns[1].metric("Layer 0 event starts", ui.fmt_int(event_count))

eligible = None
if not ui.is_error(rm_v1):
    eligible = rm_v1.get("summary", {}).get("eligible")
metric_columns[2].metric("Recovery Memory eligible events", ui.fmt_int(eligible))

pairs = None
unique_grids = None
if not ui.is_error(rm_v1):
    matched = rm_v1.get("summary", {}).get("matched", {}).get("A1_within_primary", {})
    pairs = matched.get("pairs")
    unique_grids = rm_v1.get("summary", {}).get("within_unique_grids")
metric_columns[3].metric("Within-grid pairs", ui.fmt_int(pairs))
metric_columns[4].metric("Grids represented", ui.fmt_int(unique_grids))

st.caption(
    "Counts come from the consolidated Layer 0 summary and the Recovery Memory v1 "
    "summary. Layer 1/Stage 3 use complete-case grids, so their grid count is "
    "slightly lower than the Layer 0 union."
)

st.divider()
left, right = st.columns([1.35, 1])

with left:
    st.subheader("How the pipeline fits together")
    st.markdown(
        """
1. **Layer 0 — stress detection.** Aligns rainfall and satellite indicators and
   detects stress events. It is not a recovery or fragility model.
2. **Layer 1 — corrected recovery dynamics.** A per-grid, per-calendar-month
   reference envelope (RRM) defines direction-aware recovery debt (RDI), event
   accumulation, recovery/failure flags, and SRRI.
3. **Stage 3 — fragility regimes.** Grid-level recovery features are clustered
   into descriptive regimes and summarised with curvature diagnostics.
4. **Recovery Memory — matched twin droughts.** Eligible events are matched
   within and between grids to compare subsequent recovery under inherited
   states D1 (prior NDVI non-recovery) and D0 (prior NDVI recovery).
        """
    )

with right:
    st.subheader("Coverage caveats")
    st.warning(
        "**Mahanadi is a limited-AOI pilot (1,102 grids).** It is not full-basin "
        "coverage and must not be read as a basin-wide estimate."
    )
    st.info(
        "**Kaveri:** 8 of 3,463 aligned grids lack soil-moisture observations and "
        "are excluded from complete-case Layer 1/Stage 3 processing, not imputed."
    )
    st.info(
        "**Godavari:** July LST coverage is seasonally partial. Missing July LST "
        "cells remain unknown; they are not filled or treated as normal."
    )

st.subheader("Claims and scope")
st.caption(
    "No causal, mechanistic, tipping-point, or policy claim is made. Recovery "
    "Memory estimates are associational; the within-grid and between-grid designs "
    "answer different questions. Deferred and non-headline diagnostics are not "
    "rendered as scientific results anywhere in this app; the explicit exclusion "
    "statement is kept with the source provenance on the Methodology page."
)

st.divider()
st.subheader("Read next")
guide_columns = st.columns(4)
guide_columns[0].markdown(
    "**Layer 0**\n\nSix-basin completeness, stress-event counts, and per-grid "
    "coverage. Start here for data caveats."
)
guide_columns[1].markdown(
    "**Layer 1**\n\nDirection-aware RDI, cumulative event debt, failure flags, "
    "SRRI, and per-basin event outcomes."
)
guide_columns[2].markdown(
    "**Stage 3**\n\nDescriptive fragility regimes, curvature strength, and the "
    "seeded fragility surface."
)
guide_columns[3].markdown(
    "**Recovery Memory**\n\nEligibility flow, eight recovery patterns, matched "
    "designs, M0–M3 adjustment, and the Twin Event Inspector."
)

ui.research_footer()
