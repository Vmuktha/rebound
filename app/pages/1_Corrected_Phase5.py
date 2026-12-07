"""Streamlit page for traceable Phase 5 outputs only."""

from pathlib import Path

import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parents[2]
SUMMARY_DIR = ROOT / "results" / "corrected" / "phase5-v1" / "consolidated-layer0-selected"
SUMMARY = SUMMARY_DIR / "six_basin_layer0_summary.csv"
MANIFEST = SUMMARY_DIR / "summary_manifest.json"

st.set_page_config(page_title="REBOUND corrected Phase 5", layout="wide")
st.title("REBOUND corrected Phase 5: verified Layer 0")
st.caption("Experimental corrected output. It is not a reproduction or validation of published downstream results.")

if not SUMMARY.is_file() or not MANIFEST.is_file():
    st.info("No verified Phase 5 Layer 0 summary is available yet.")
    st.stop()

summary = pd.read_csv(SUMMARY)
st.subheader("Six-basin data completeness and Layer 0 stress")
st.dataframe(
    summary[["basin", "grid_ids", "union_rows", "complete_case_rows", "incomplete_rows", "complete_case_fraction", "stress_fraction_complete_cases", "event_starts", "event_ends"]],
    use_container_width=True,
    hide_index=True,
)
st.bar_chart(summary.set_index("basin")["stress_fraction_complete_cases"])
st.image(str(SUMMARY_DIR / "six_basin_layer0_stress_fraction.png"), caption="Source and configuration are recorded in summary_manifest.json.")

st.subheader("Unavailable pending scientific decisions")
st.warning(
    "RDI, SRRI, curvature, AFRI, predictive validation, stability, intervention, and SPI validation are unavailable. "
    "They are not displayed as validated metrics because the repository does not yet have approved recovery, target, cluster, label, and estimand definitions."
)
