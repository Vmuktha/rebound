"""Twin Event Inspector — Recovery Memory & Twin-Drought extension.

This page is deliberately read-only. It reads matched pairs and real event
trajectories from the REBOUND API. Every plotted point is an observed
grid-month and every panel title carries the real basin, grid and event IDs.
Derived, estimated and exploratory quantities are labelled as such.
"""

from __future__ import annotations

import os

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

API = os.environ.get("REBOUND_API_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Twin Event Inspector", layout="wide")


@st.cache_data(ttl=30, show_spinner=False)
def api_get(path: str):
    try:
        response = requests.get(API + path, timeout=60)
        response.raise_for_status()
        return response.json()
    except Exception as exc:  # noqa: BLE001 - surfaced honestly
        return {"__error__": f"{type(exc).__name__}: {exc}"}


def is_error(payload) -> bool:
    return isinstance(payload, dict) and "__error__" in payload


st.title("Twin Event Inspector")
st.caption(
    "Recovery Memory & Twin-Drought extension: real matched pairs from the "
    "corrected Layer 0/1 outputs. Observed points are grid-month values; "
    "derived, estimated and exploratory quantities are labelled."
)

health = api_get("/api/health")
if is_error(health):
    st.error(
        f"The REBOUND API is not reachable at `{API}`. Start it with "
        "`python -m rebound.api.server --port 8000`, then reload."
    )
    st.stop()

if not health.get("stages", {}).get("recovery_memory"):
    st.warning(
        "Recovery Memory implementation outputs are not available. Run "
        "`python -m rebound.research_extensions.recovery_memory.pipeline` first."
    )
    st.stop()

summary = api_get("/api/recovery-memory/summary")
if is_error(summary):
    st.error(summary["__error__"])
    st.stop()

sample = summary.get("summary", {})
st.sidebar.header("Sample")
st.sidebar.metric("Eligible events", f"{int(sample.get('eligible', 0)):,}")
st.sidebar.metric("All-three events", f"{int(sample.get('all3', 0)):,}")
st.sidebar.metric("Preferred pairs", f"{int(sample.get('matched', {}).get('A_all_primary', {}).get('pairs', 0)):,}")
st.sidebar.caption(
    "Pairs are repeated events in the same grid where relevant; they are not "
    "independent observations. Mahanadi is a limited-AOI pilot."
)

basins = ["POOLED", "godavari", "kaveri", "krishna", "narmada", "sabarmati", "mahanadi"]
requested_basin = st.query_params.get("basin", "godavari")
basin = st.sidebar.selectbox(
    "Basin", basins, index=basins.index(requested_basin) if requested_basin in basins else 1
)
set_labels = {
    "A_all_primary": "Preferred pair (within-grid first, then between-grid)",
    "A1_within_primary": "Within-grid self-match",
    "A2_between_primary": "Between-grid match",
}
requested_set = st.query_params.get("set", "A_all_primary")
set_name = st.sidebar.selectbox(
    "Matched set",
    list(set_labels),
    index=list(set_labels).index(requested_set) if requested_set in set_labels else 0,
    format_func=lambda key: set_labels[key],
)

payload = api_get(
    f"/api/recovery-memory/pairs?basin={basin}&set={set_name}&limit=all"
)
if is_error(payload):
    st.error(payload["__error__"])
    st.stop()

pairs = pd.DataFrame(payload.get("pairs", []))
if pairs.empty:
    st.info("No matched pairs are available for this basin and set.")
    st.stop()

st.subheader(f"{set_labels[set_name]} — {basin.title()} ({len(pairs):,} pairs)")
st.caption(
    "Select a real pair. The exposed event has an unresolved inherited state "
    "(D=1); the control event has a recovered inherited state (D=0)."
)

pairs = pairs.sort_values(["abs_delta_S_z", "pair_id"]).reset_index(drop=True)
option_labels = [
    f"{row.pair_id} | grid {row.exposed_grid_id} | events {row.exposed_event_id} vs {row.control_event_id} | |ΔS|={row.abs_delta_S_z:.3f} SD"
    for row in pairs.itertuples()
]
selected = st.selectbox("Matched pair", range(len(pairs)), format_func=lambda i: option_labels[i])
pair_id = pairs.loc[selected, "pair_id"]

detail = api_get(f"/api/recovery-memory/pairs/{pair_id}")
if is_error(detail):
    st.error(detail["__error__"])
    st.stop()

pair = detail["pair"]
st.markdown(
    f"**Pair `{pair['pair_id']}`** · {pair['basin'].title()} · "
    f"grid `{pair['exposed_grid_id']}` · "
    f"exposed event `{pair['exposed_event_id']}` (D={int(pair['exposed_D'])}) vs "
    f"control event `{pair['control_event_id']}` (D={int(pair['control_D'])}) · "
    f"|ΔS| = **{pair['abs_delta_S_z']:.3f} SD**"
)

meta = pd.DataFrame(
    [
        {
            "role": "exposed",
            "event_key": pair["exposed_event_key"],
            "grid_key": pair["exposed_grid_key"],
            "event_id": pair["exposed_event_id"],
            "start": pair["exposed_start"],
            "current_severity_S": pair["exposed_S"],
            "inherited_state_D": pair["exposed_D"],
        },
        {
            "role": "control",
            "event_key": pair["control_event_key"],
            "grid_key": pair["control_grid_key"],
            "event_id": pair["control_event_id"],
            "start": pair["control_start"],
            "current_severity_S": pair["control_S"],
            "inherited_state_D": pair["control_D"],
        },
    ]
)
st.dataframe(meta, use_container_width=True, hide_index=True)

panels = [
    ("rainfall", "Rainfall (mm month⁻¹)"),
    ("ndvi", "NDVI"),
    ("soil_moisture", "Soil moisture"),
    ("lst", "LST (°C)"),
]
colors = {"exposed": "#b2182b", "control": "#2166ac"}
fig = go.Figure()
for index, (col, _) in enumerate(panels):
    for side in ("exposed", "control"):
        rows = pd.DataFrame(detail["series"][side]["rows"])
        if rows.empty:
            continue
        obs = rows[rows["observed"] == 1].sort_values("rel_month")
        label = f"{side.title()} (D={int(pair[f'{side}_D'])})"
        fig.add_trace(
            go.Scatter(
                x=obs["rel_month"],
                y=obs[col],
                name=label,
                legendgroup=side,
                showlegend=(index == 0),
                line=dict(color=colors[side], width=2, dash="solid" if side == "exposed" else "dot"),
                marker=dict(size=4),
                visible=(index == 0),
                customdata=obs[["date", "phase", "provenance"]],
                hovertemplate=(
                    "month %{x}<br>value %{y}<br>%{customdata[0]}<br>"
                    "%{customdata[1]} · %{customdata[2]}<extra></extra>"
                ),
            )
        )

buttons = []
for index, (col, label) in enumerate(panels):
    visible = [False] * (len(panels) * 2)
    visible[2 * index] = True
    visible[2 * index + 1] = True
    buttons.append(
        dict(
            label=label,
            method="update",
            args=[{"visible": visible}, {"yaxis": {"title": label}}],
        )
    )
fig.update_layout(
    height=480,
    updatemenus=[dict(type="buttons", direction="right", x=0.0, y=1.15, buttons=buttons)],
    title=f"Pair {pair['pair_id']} — real event trajectories",
    xaxis_title="Months relative to current stress start",
    yaxis_title="NDVI",
    legend=dict(orientation="h"),
)
st.plotly_chart(fig, use_container_width=True)

with st.expander("Provenance: observed vs derived vs estimated vs exploratory"):
    st.markdown(
        f"""
- **Observed:** NDVI, LST, soil moisture and rainfall are observed grid-month values
  (`observed == 1`) taken from the immutable corrected Layer 0/1 outputs.
- **Derived:** `rel_month`, `phase` and the RRM low/high bands are derived from
  observed dates and the reference model; they are not independent measurements.
- **Estimated:** matched risk differences and their 95% intervals are model
  estimates from `experiment_a_effects.csv`, not pair-level observations.
- **Exploratory:** phase-space geometry and the S × D interaction are exploratory;
  they are not plotted here as pair-level evidence.

This pair is a matched association, not a causal twin experiment. Repeated
events in the same grid and repeated controls are not independent.
        """
    )

st.markdown("---")
st.subheader("Matched effect for this set (estimated)")
effects = pd.DataFrame(summary.get("tables", {}).get("effects_pooled", []))
if not effects.empty:
    view = effects[(effects["set"] == set_name) & (effects["outcome"] == "recovery_achieved_ndvi")]
    if basin != "POOLED":
        view = pd.concat(
            [view[view["basin"] == "POOLED"], view[view["basin"] == basin]],
            ignore_index=True,
        )
    st.dataframe(
        view[
            [
                "basin",
                "outcome",
                "n_pairs_complete",
                "n_exposed_grids",
                "exposed_mean",
                "control_mean",
                "effect",
                "ci_low",
                "ci_high",
                "effect_scale",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        "Risk difference is exposed minus control for NDVI recovery completion. "
        "Clusters resample exposed grids; pairs are not independent observations."
    )
else:
    st.info("Estimated effects are not available.")

st.caption(
    "No tipping-point, irreversibility or causal claim is made. "
    "Mahanadi is a limited-AOI pilot and is not full-basin coverage."
)
