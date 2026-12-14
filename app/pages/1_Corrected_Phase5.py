"""Legacy compatibility page for the verified Layer 0 summary.

The main REBOUND navigation now exposes the full Layer 0, Layer 1, Stage 3,
Recovery Memory, and methodology views. This file is retained so old links do
not break; it reads the same consolidated Layer 0 summary and points to the
current page.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

import ui_common as ui

st.set_page_config(page_title="REBOUND Layer 0", layout="wide")
st.title("REBOUND Layer 0 — verified summary")
st.caption(
    "This legacy entry point is retained for compatibility. The current Layer 0 "
    "view includes per-basin coverage, monthly observation availability, and run "
    "manifests."
)

payload = ui.api_get("/api/layer0")
if ui.is_error(payload):
    ui.show_error(payload)
    st.stop()

summary = pd.DataFrame(payload.get("per_basin", []))
if summary.empty:
    st.info("No verified Layer 0 summary is available.")
    st.stop()

st.subheader("Six-basin data completeness and Layer 0 stress")
st.dataframe(
    summary[
        [
            "basin",
            "grid_ids",
            "union_rows",
            "complete_case_rows",
            "incomplete_rows",
            "complete_case_fraction",
            "stress_fraction_complete_cases",
            "event_starts",
            "event_ends",
        ]
    ],
    use_container_width=True,
    hide_index=True,
)
st.bar_chart(summary.set_index("basin")["stress_fraction_complete_cases"])
st.info(
    "Mahanadi is a limited-AOI pilot (1,102 grids). Kaveri excludes 8 "
    "soil-moisture-incomplete grids from complete-case processing. Missing values "
    "remain unknown."
)
st.page_link("views/layer0.py", label="Open the current Layer 0 page", icon="🛰️")
ui.research_footer()
