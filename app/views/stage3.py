"""Stage 3 — descriptive fragility regimes and curvature."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import ui_common as ui

ui.require_health(required=("stage3",))

st.title("Stage 3 — fragility regimes")
st.caption(
    "Source: `results/corrected/stage3-v2-final/`. Grid-level recovery features "
    "are clustered into descriptive regimes and summarised with a seeded "
    "random-forest fragility surface."
)

payload = ui.api_get("/api/stage3")
if ui.is_error(payload):
    ui.show_error(payload)
    st.stop()

st.info(
    "Clustering describes structure in the recovery features. It does **not** "
    "prove an ecological mechanism, a tipping point, or a causal regime. Grids "
    "without an in-window SRRI remain unknown and are never labelled non-fragile."
)

summary = pd.DataFrame(payload.get("basin_summary", []))
if summary.empty:
    st.info("Stage 3 basin summary is not available.")
    st.stop()

view = summary[
    [
        "basin",
        "coverage",
        "grids",
        "grids_complete_features",
        "grids_unknown_srri",
        "clusters",
        "silhouette",
        "curvature_strength",
        "interaction_strength",
        "extreme_fragility_rate",
        "srri_in_window_mean",
    ]
].copy()
view["basin"] = view["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
view["extreme_fragility_rate"] = view["extreme_fragility_rate"].map(ui.fmt_pct)
view = view.rename(
    columns={
        "basin": "Basin",
        "coverage": "Coverage",
        "grids": "Grids",
        "grids_complete_features": "Complete features",
        "grids_unknown_srri": "Unknown SRRI",
        "clusters": "Regimes",
        "silhouette": "Silhouette",
        "curvature_strength": "Curvature strength",
        "interaction_strength": "Interaction strength",
        "extreme_fragility_rate": "Extreme-fragility rate",
        "srri_in_window_mean": "Mean in-window SRRI",
    }
)
st.subheader("Six-basin fragility summary")
st.dataframe(view, use_container_width=True, hide_index=True)
st.caption(
    "Extreme fragility is the within-basin top 5% of SRRI percentile. Unknown "
    "SRRI is excluded from the label, not coded as non-fragile."
)

chart = summary.copy()
chart["basin_label"] = chart["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
fig = px.bar(
    chart,
    x="basin_label",
    y="curvature_strength",
    color="coverage",
    labels={"basin_label": "Basin", "curvature_strength": "Curvature strength", "coverage": "Coverage"},
    title="Curvature strength by basin",
    color_discrete_map={"available-data": "#2e6f95", "limited-AOI pilot": "#b5651d"},
)
fig.update_layout(height=380)
st.plotly_chart(fig, use_container_width=True)

st.divider()
st.subheader("Cluster-count selection and curvature diagnostics")
left, right = st.columns([1, 1])
with left:
    selection = pd.DataFrame(payload.get("cluster_selection", []))
    if not selection.empty:
        selection["basin"] = selection["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
        selection_fig = px.line(
            selection,
            x="k",
            y="silhouette",
            color="basin",
            markers=True,
            labels={"k": "Number of regimes (k)", "silhouette": "Silhouette", "basin": "Basin"},
            title="Silhouette selection over k = 2…5",
        )
        selection_fig.update_layout(height=380)
        st.plotly_chart(selection_fig, use_container_width=True)
with right:
    curvature = pd.DataFrame(payload.get("curvature_metrics", []))
    if not curvature.empty:
        curvature = curvature[["basin", "curvature_strength", "interaction_strength", "n_grids_modelled", "surface_grid_res", "seed"]]
        curvature["basin"] = curvature["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
        st.markdown("**Curvature model provenance**")
        st.dataframe(curvature, use_container_width=True, hide_index=True)

bootstrap = pd.DataFrame(payload.get("curvature_bootstrap", []))
if not bootstrap.empty:
    with st.expander("Curvature bootstrap variability"):
        bootstrap["basin"] = bootstrap["basin"].map(lambda value: ui.BASIN_LABELS.get(value, value))
        st.dataframe(bootstrap, use_container_width=True, hide_index=True)
        st.caption(
            "Bootstrap resampling is a model-variability diagnostic, not a "
            "confidence interval for an ecological threshold."
        )

st.divider()
st.subheader("Inspect one basin")
basin = st.selectbox(
    "Basin",
    ui.BASINS,
    format_func=lambda value: ui.BASIN_LABELS[value],
)

row = summary[summary["basin"] == basin]
if row.empty:
    st.info("No Stage 3 summary row for this basin.")
    st.stop()
row = row.iloc[0]
metrics = st.columns(5)
metrics[0].metric("Grids", ui.fmt_int(row.get("grids")))
metrics[1].metric("Regimes", ui.fmt_int(row.get("clusters")))
metrics[2].metric("Silhouette", ui.fmt_num(row.get("silhouette"), 3))
metrics[3].metric("Curvature strength", ui.fmt_num(row.get("curvature_strength"), 5))
metrics[4].metric("Extreme fragility", ui.fmt_pct(row.get("extreme_fragility_rate")))
if row.get("coverage") == "limited-AOI pilot":
    st.warning("Mahanadi is a limited-AOI pilot (1,102 grids); this is not full-basin coverage.")
else:
    st.info(row.get("coverage_note", "Available-data coverage."))

surface_payload = ui.api_get(f"/api/basins/{basin}/fragility-surface")
clusters_payload = ui.api_get(f"/api/basins/{basin}/clusters")
surface_col, profile_col = st.columns([1.3, 1])

with surface_col:
    if ui.is_error(surface_payload):
        ui.show_error(surface_payload)
    else:
        surface = np.array(surface_payload.get("surface", []), dtype=float)
        surface_fig = px.imshow(
            surface,
            origin="lower",
            aspect="auto",
            color_continuous_scale="inferno",
            labels=dict(
                x="Soil-moisture RDI percentile",
                y="NDVI RDI percentile",
                color="Predicted SRRI percentile",
            ),
            title=f"{ui.BASIN_LABELS[basin]}: seeded random-forest fragility surface",
        )
        surface_fig.update_layout(height=460)
        st.plotly_chart(surface_fig, use_container_width=True)
        st.caption(
            "The surface is a model summary over six recovery features, not an "
            "observed ecological phase diagram. The target and predictors are "
            "documented in the Stage 3 manifest."
        )

with profile_col:
    if ui.is_error(clusters_payload):
        ui.show_error(clusters_payload)
    else:
        profiles = pd.DataFrame(clusters_payload.get("profiles", []))
        if profiles.empty:
            st.info("Regime profiles are not available for this basin.")
        else:
            st.markdown("**Regime profiles (mean within regime)**")
            st.dataframe(profiles, use_container_width=True, hide_index=True)
            if "extreme_fragility" in profiles.columns:
                profile_fig = px.bar(
                    profiles,
                    x="cluster",
                    y="extreme_fragility",
                    color="extreme_fragility",
                    color_continuous_scale="oranges",
                    labels={"cluster": "Regime", "extreme_fragility": "Extreme-fragility incidence"},
                    title="Extreme-fragility incidence by regime",
                )
                profile_fig.update_layout(height=340)
                st.plotly_chart(profile_fig, use_container_width=True)

st.caption(
    "No clustering result is interpreted as proof of an ecological mechanism. "
    "Deferred and non-headline diagnostics are not rendered as scientific "
    "results in this view."
)
ui.research_footer()
