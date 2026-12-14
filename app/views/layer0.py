"""Layer 0 — verified stress detection and coverage."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import ui_common as ui

ui.require_health(required=("layer0",))

st.title("Layer 0 — stress detection")
st.caption(
    "Source: `results/corrected/phase5-v1/consolidated-layer0-selected/`. "
    "Layer 0 aligns rainfall, NDVI, LST, and soil moisture and detects stress "
    "events. It does not compute RDI, SRRI, recovery failure, or fragility."
)

payload = ui.api_get("/api/layer0")
if ui.is_error(payload):
    ui.show_error(payload)
    st.stop()

summary = pd.DataFrame(payload.get("per_basin", []))
if summary.empty:
    st.info("No Layer 0 consolidated summary is available.")
    st.stop()

manifest = payload.get("manifest", {})
st.info(
    "The consolidated summary uses one **selected run per basin**. Narmada and "
    "Mahanadi point to their re-run directories; every selected run has a "
    "hash-recorded manifest."
)

display = summary[
    [
        "basin",
        "coverage",
        "grid_ids",
        "union_rows",
        "complete_case_rows",
        "incomplete_rows",
        "complete_case_fraction",
        "stress_fraction_complete_cases",
        "event_starts",
        "event_ends",
        "selected_run",
    ]
].copy()
display["basin"] = display["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
display["complete_case_fraction"] = display["complete_case_fraction"].map(ui.fmt_pct)
display["stress_fraction_complete_cases"] = display["stress_fraction_complete_cases"].map(ui.fmt_pct)
display = display.rename(
    columns={
        "basin": "Basin",
        "coverage": "Coverage",
        "grid_ids": "Grids",
        "union_rows": "Union rows",
        "complete_case_rows": "Complete-case rows",
        "incomplete_rows": "Incomplete rows",
        "complete_case_fraction": "Complete-case fraction",
        "stress_fraction_complete_cases": "Stress fraction (complete cases)",
        "event_starts": "Event starts",
        "event_ends": "Event ends",
        "selected_run": "Selected run",
    }
)
st.subheader("Six-basin completeness and stress-event counts")
st.dataframe(display, use_container_width=True, hide_index=True)

chart = summary.copy()
chart["basin_label"] = chart["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
fig = px.bar(
    chart,
    x="basin_label",
    y="stress_fraction_complete_cases",
    color="coverage",
    text=chart["stress_fraction_complete_cases"].map(lambda value: f"{100 * value:.1f}%"),
    labels={
        "basin_label": "Basin",
        "stress_fraction_complete_cases": "Stress fraction of complete-case grid-months",
        "coverage": "Coverage",
    },
    title="Stress observations as a share of complete-case grid-months",
    color_discrete_map={"available-data": "#2e6f95", "limited-AOI pilot": "#b5651d"},
)
fig.update_traces(textposition="outside")
fig.update_layout(height=420, yaxis_tickformat=".0%")
st.plotly_chart(fig, use_container_width=True)

st.divider()
st.subheader("Coverage caveats")
caveat_columns = st.columns(3)
caveat_columns[0].warning(
    "**Godavari — July LST.** July LST coverage is seasonally partial in most "
    "grids. Missing July LST cells remain unknown; they are not imputed or "
    "treated as normal."
)
caveat_columns[1].info(
    "**Kaveri — soil moisture.** 8 of 3,463 aligned grids have no soil-moisture "
    "observations and are excluded from complete-case Layer 1/Stage 3 "
    "processing, not imputed."
)
caveat_columns[2].warning(
    "**Mahanadi — limited AOI.** 1,102 grids. This is a pilot, not full-basin "
    "coverage; do not compare its rates as a basin-wide estimate."
)

st.divider()
st.subheader("Inspect one basin")
basin = st.selectbox(
    "Basin",
    ui.BASINS,
    format_func=lambda value: ui.BASIN_LABELS[value],
)

detail = ui.api_get(f"/api/layer0/{basin}")
if ui.is_error(detail):
    ui.show_error(detail)
    st.stop()

record = detail.get("summary", {})
metrics = st.columns(5)
metrics[0].metric("Grids", ui.fmt_int(record.get("grid_ids")))
metrics[1].metric("Complete-case fraction", ui.fmt_pct(record.get("complete_case_fraction")))
metrics[2].metric("Event starts", ui.fmt_int(record.get("event_starts")))
metrics[3].metric("Event ends", ui.fmt_int(record.get("event_ends")))
metrics[4].metric("Incomplete rows", ui.fmt_int(record.get("incomplete_rows")))

if detail.get("coverage") == "limited-AOI pilot":
    st.warning(detail.get("caveat"))
else:
    st.info(detail.get("caveat", ""))

left, right = st.columns([1, 1.5])

with left:
    histogram = pd.DataFrame(detail.get("coverage_histogram", []))
    if not histogram.empty:
        hist_fig = px.bar(
            histogram,
            x="complete_case_fraction_bin",
            y="grids",
            labels={
                "complete_case_fraction_bin": "Complete-case fraction",
                "grids": "Grids",
            },
            title=f"{ui.BASIN_LABELS[basin]}: per-grid complete-case coverage",
            color_discrete_sequence=["#2e6f95"],
        )
        hist_fig.update_layout(height=380)
        st.plotly_chart(hist_fig, use_container_width=True)

    missing = detail.get("missing_totals", {})
    st.markdown("**Missing-cell totals across the basin**")
    st.dataframe(
        pd.DataFrame(
            [
                {"Variable": "Rainfall", "Missing grid-months": missing.get("rainfall_missing", 0)},
                {"Variable": "NDVI", "Missing grid-months": missing.get("ndvi_missing", 0)},
                {"Variable": "LST", "Missing grid-months": missing.get("lst_missing", 0)},
                {"Variable": "Soil moisture", "Missing grid-months": missing.get("soil_moisture_missing", 0)},
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
    if detail.get("july_lst_partial_grids") is not None:
        st.caption(
            f"July LST is partial in {detail['july_lst_partial_grids']:,} grids; "
            f"{detail.get('july_lst_all_missing_grids', 0):,} grids have no July LST "
            "observation at all. Both remain unknown, never imputed."
        )

with right:
    monthly = pd.DataFrame(detail.get("monthly", []))
    if monthly.empty:
        st.info("Monthly observation coverage is not available for this basin.")
    else:
        monthly["date"] = pd.to_datetime(monthly["date"])
        figure = go.Figure()
        for column, label, color in (
            ("rainfall_observed", "Rainfall", "#4c78a8"),
            ("ndvi_observed", "NDVI", "#2e7d32"),
            ("lst_observed", "LST", "#c62828"),
            ("soil_moisture_observed", "Soil moisture", "#8d6e63"),
        ):
            if column in monthly.columns:
                figure.add_trace(
                    go.Scatter(
                        x=monthly["date"],
                        y=monthly[column],
                        name=label,
                        line=dict(width=2, color=color),
                    )
                )
        figure.add_trace(
            go.Scatter(
                x=monthly["date"],
                y=monthly["grids"],
                name="Total grids",
                line=dict(width=1, dash="dot", color="#777777"),
            )
        )
        figure.update_layout(
            height=460,
            title=f"{ui.BASIN_LABELS[basin]}: observed grids per month",
            yaxis_title="Grids with an observation",
            legend=dict(orientation="h"),
            hovermode="x unified",
        )
        st.plotly_chart(figure, use_container_width=True)

with st.expander("Selected run manifest and provenance"):
    run = detail.get("run_manifest") or {}
    st.write(
        {
            "selected_run": detail.get("selected_run"),
            "status": run.get("status"),
            "created_utc": run.get("created_utc"),
            "run_id": run.get("run_id"),
            "config_path": run.get("config_path"),
            "config_sha256": ui.short_hash(run.get("config_sha256")),
            "output files hashed": len(run.get("output_hashes", {}) or {}),
            "blocked layers": run.get("blocked_layers"),
        }
    )
    st.caption(
        "A status of `partial-success-layer0-only` is expected: Layer 0 is "
        "complete for this run, while downstream scientific layers were blocked "
        "at that earlier decision point and were later run in their own packages."
    )

st.caption(
    "Layer 0 is descriptive. It does not establish recovery, fragility, or "
    "causal attribution. The consolidated manifest records unavailable "
    "downstream metrics explicitly."
)
ui.research_footer()
