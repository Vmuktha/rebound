"""Layer 1 — corrected, direction-aware recovery dynamics."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import ui_common as ui

ui.require_health(required=("layer1",))

st.title("Layer 1 — corrected recovery dynamics")
st.caption(
    "Source: `results/corrected/layer1-v2-final/`. These are the direction-aware "
    "RDI/RRM outputs, not the historical symmetric-debt implementation."
)

payload = ui.api_get("/api/layer1")
if ui.is_error(payload):
    ui.show_error(payload)
    st.stop()

facts = payload.get("facts", {})
directions = facts.get("rdi_direction", {})

st.subheader("What is being measured")
definition_columns = st.columns(3)
definition_columns[0].markdown(
    "**Instantaneous debt (RDI)**\n\n"
    "One-sided adverse deviation outside the per-grid, per-calendar-month RRM "
    "envelope. Inside the envelope and on the favourable side debt is exactly "
    "zero. Missing observations or unavailable baselines remain **unknown (NaN)**."
)
definition_columns[1].markdown(
    "**Cumulative event debt**\n\n"
    "RDI accumulated **within one recovery window**. It resets at each new event "
    "and outside the window. It is not the same as instantaneous debt."
)
definition_columns[2].markdown(
    "**Failure**\n\n"
    "A separate event-level assessment: persistent degradation uses a 4-month "
    "direction-aware adverse slope; recovery failure combines delayed/failed "
    "recovery. Unassessable events are never counted as success or failure."
)

direction_frame = pd.DataFrame(
    [
        {"Indicator": "NDVI", "Adverse direction": directions.get("ndvi", "unknown")},
        {"Indicator": "LST", "Adverse direction": directions.get("lst", "unknown")},
        {"Indicator": "Soil moisture", "Adverse direction": directions.get("soil_moisture", "unknown")},
    ]
)
with st.expander("Effective direction convention, RRM parameters, and SRRI", expanded=False):
    st.dataframe(direction_frame, use_container_width=True, hide_index=True)
    rrm = facts.get("rrm", {})
    st.markdown(
        f"""
- **RRM envelope:** {rrm.get('method', 'per-calendar-month median/IQR')}; gamma = `{rrm.get('gamma')}`;
  minimum stable baseline samples = `{rrm.get('min_samples')}`; width floor = `{rrm.get('min_width')}`.
- **RDI:** {facts.get('rdi')}
- **Cumulative debt:** {facts.get('cumulative')}
- **Failure:** {facts.get('failure')}
- **SRRI:** {facts.get('srri')}
- **Scope:** {facts.get('scope')}
        """
    )

validation = payload.get("validation", {})
validation_passed = validation.get("all_passed")
if validation_passed is True:
    st.success("Combined Layer 1 v2 validation: all six basins passed the direction, RDI, and checkpoint checks.")
elif validation_passed is False:
    st.error("Combined Layer 1 v2 validation reports at least one failed basin. Read the validation report before interpreting these outputs.")
else:
    st.info("Combined Layer 1 validation status is unavailable.")

st.divider()
st.subheader("Six-basin execution and coverage")
comparison = pd.DataFrame(payload.get("comparison", []))
if comparison.empty:
    st.info("Layer 1 basin comparison table is not available.")
else:
    view = comparison[
        [
            "basin",
            "coverage",
            "grids",
            "observed_grid_months",
            "events",
            "basin_months",
            "date_first",
            "date_last",
            "checkpoint_matched",
        ]
    ].copy()
    view["basin"] = view["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
    view["observed_grid_months"] = view["observed_grid_months"].map(ui.fmt_int)
    view["grids"] = view["grids"].map(ui.fmt_int)
    view["events"] = view["events"].map(ui.fmt_int)
    view = view.rename(
        columns={
            "basin": "Basin",
            "coverage": "Coverage",
            "grids": "Grids",
            "observed_grid_months": "Observed grid-months",
            "events": "Events",
            "basin_months": "Months",
            "date_first": "First month",
            "date_last": "Last month",
            "checkpoint_matched": "Checkpoint matched",
        }
    )
    st.dataframe(view, use_container_width=True, hide_index=True)
    st.caption(
        "Kaveri is complete-case after excluding 8 soil-moisture-incomplete grids. "
        "Mahanadi is a 1,102-grid limited-AOI pilot."
    )

st.subheader("In-window SRRI and mean RDI by basin")
cross = pd.DataFrame(payload.get("cross_basin_srri", []))
if not cross.empty:
    cross_view = cross[
        [
            "basin",
            "srri_in_window_mean",
            "srri_in_window_median",
            "n_srri_in_window",
            "mean_rdi_ndvi_in_window",
            "mean_rdi_lst_in_window",
            "mean_rdi_soil_moisture_in_window",
        ]
    ].copy()
    cross_view["basin"] = cross_view["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
    cross_view = cross_view.rename(
        columns={
            "basin": "Basin",
            "srri_in_window_mean": "Mean in-window SRRI",
            "srri_in_window_median": "Median in-window SRRI",
            "n_srri_in_window": "Grid-months with SRRI",
            "mean_rdi_ndvi_in_window": "Mean RDI NDVI",
            "mean_rdi_lst_in_window": "Mean RDI LST",
            "mean_rdi_soil_moisture_in_window": "Mean RDI soil moisture",
        }
    )
    st.dataframe(cross_view, use_container_width=True, hide_index=True)
    chart = cross.copy()
    chart["basin_label"] = chart["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
    fig = px.bar(
        chart,
        x="basin_label",
        y=["mean_rdi_ndvi_in_window", "mean_rdi_lst_in_window", "mean_rdi_soil_moisture_in_window"],
        barmode="group",
        labels={"value": "Mean in-window RDI", "basin_label": "Basin", "variable": "Indicator"},
        title="Mean in-window instantaneous debt by indicator",
    )
    fig.update_layout(height=420, legend_title_text="Indicator")
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Cross-basin SRRI summary is not available.")

st.divider()
st.subheader("Inspect one basin")
basin = st.selectbox(
    "Basin",
    ui.BASINS,
    format_func=lambda value: ui.BASIN_LABELS[value],
)
detail = ui.api_get(f"/api/layer1/{basin}")
if ui.is_error(detail):
    ui.show_error(detail)
    st.stop()

if detail.get("coverage") == "limited-AOI pilot":
    st.warning(detail.get("coverage_note"))
else:
    st.info(detail.get("coverage_note"))

monthly = pd.DataFrame(detail.get("monthly", []))
if monthly.empty:
    st.info("Monthly SRRI is not available for this basin.")
else:
    monthly["date"] = pd.to_datetime(monthly["date"])
    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=monthly["date"],
            y=monthly["srri_mean_in_window"],
            name="Mean in-window SRRI",
            line=dict(width=3, color="#2e6f95"),
        )
    )
    figure.add_trace(
        go.Bar(
            x=monthly["date"],
            y=monthly["n_recovery_failure_grids"],
            name="Recovery-failure grids",
            marker_color="#c62828",
            opacity=0.35,
            yaxis="y2",
        )
    )
    figure.update_layout(
        height=470,
        title=f"{ui.BASIN_LABELS[basin]}: in-window SRRI and recovery-failure counts",
        yaxis=dict(title="Mean in-window SRRI"),
        yaxis2=dict(title="Recovery-failure grids", overlaying="y", side="right", showgrid=False),
        legend=dict(orientation="h"),
        hovermode="x unified",
    )
    st.plotly_chart(figure, use_container_width=True)
    metrics = st.columns(4)
    metrics[0].metric("Months with in-window SRRI", ui.fmt_int(monthly["srri_mean_in_window"].notna().sum()))
    metrics[1].metric("Peak failure grids", ui.fmt_int(monthly["n_recovery_failure_grids"].max()))
    metrics[2].metric("Events started", ui.fmt_int(monthly["n_events_started"].fillna(0).sum()))
    metrics[3].metric("Events ended", ui.fmt_int(monthly["n_events_ended"].fillna(0).sum()))

st.markdown("**Event-level outcomes by indicator**")
events = pd.DataFrame()
for indicator, rows in (detail.get("events_by_indicator") or {}).items():
    if rows:
        events = pd.concat([events, pd.DataFrame(rows)], ignore_index=True)
if events.empty:
    st.info("Event-level outcomes are not available for this basin.")
else:
    events = events.rename(
        columns={
            "indicator": "Indicator",
            "events": "Events",
            "assessable": "Assessable",
            "recovered": "Recovered",
            "recovery_failure": "Recovery failure",
            "persistent_degradation": "Persistent degradation",
            "delayed_recovery_failure": "Delayed / failed",
            "false_recovery": "False recovery",
            "max_rdi": "Max RDI",
        }
    )
    st.dataframe(events, use_container_width=True, hide_index=True)
    st.caption(
        "Event flags are only meaningful for assessable events. Non-assessable "
        "events remain unknown and are never counted as failures. Censoring at "
        "month 6 is retained as censoring."
    )

with st.expander("RRM baseline availability and event-status counts"):
    baselines = pd.DataFrame(detail.get("baseline_summary", []))
    if not baselines.empty:
        st.markdown("**RRM baseline rows per grid-month envelope**")
        st.dataframe(baselines, use_container_width=True, hide_index=True)
    statuses = pd.DataFrame(detail.get("event_status_counts", []))
    if not statuses.empty:
        st.markdown("**Event status counts**")
        st.dataframe(statuses, use_container_width=True, hide_index=True)

st.caption(
    "Layer 1 is descriptive recovery diagnostics. It does not establish causal "
    "attribution, area-weighted basin risk, or statistical significance."
)
ui.research_footer()
