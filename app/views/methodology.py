"""Methodology and data provenance."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

import ui_common as ui

ui.require_health(required=())

st.title("Methodology & data provenance")
st.caption(
    "Every panel in this app reads the immutable corrected outputs through the "
    "read-only REBOUND API. The frontend does not recompute, regenerate, rename, "
    "or delete any scientific result."
)

payload = ui.api_get("/api/provenance")
if ui.is_error(payload):
    ui.show_error(payload)
    st.stop()

datasets = payload.get("datasets", {})

st.subheader("Dataset versions and roots")
rows = []
for key, record in datasets.items():
    if not isinstance(record, dict):
        continue
    rows.append(
        {
            "Dataset": key,
            "Path": record.get("path"),
            "Status / role": record.get("status") or record.get("role") or record.get("task"),
            "Created (UTC)": record.get("created_utc"),
        }
    )
st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

st.divider()
st.subheader("Layer 0 selected runs")
layer0 = datasets.get("layer0", {})
selected_runs = layer0.get("selected_runs", {})
if selected_runs:
    run_rows = []
    for basin, record in selected_runs.items():
        run_rows.append(
            {
                "Basin": ui.BASIN_LABELS.get(basin, basin),
                "Selected run": record.get("directory"),
                "Status": record.get("status"),
                "Created (UTC)": record.get("created_utc"),
                "Run ID": record.get("run_id"),
                "Config SHA-256": ui.short_hash(record.get("config_sha256")),
                "Output files hashed": record.get("output_hashes"),
            }
        )
    st.dataframe(pd.DataFrame(run_rows), use_container_width=True, hide_index=True)
    st.caption(
        "The Layer 0 manifest records `partial-success-layer0-only` because later "
        "scientific layers were blocked at that decision point. Those layers were "
        "later run in their own packages; this status is not hidden or rewritten."
    )

layer1 = datasets.get("layer1", {})
stage3 = datasets.get("stage3", {})
left, right = st.columns(2)
with left:
    st.subheader("Layer 1 provenance")
    st.write(
        {
            "Task": layer1.get("task"),
            "Created (UTC)": layer1.get("created_utc"),
            "Config path": layer1.get("config_path"),
            "Basins": ", ".join(layer1.get("basins", []) or []),
            "Methodology SHA-256": ui.short_hash((layer1.get("methodology") or {}).get("sha256")),
        }
    )
    st.caption(
        "Layer 1 combined validation passed all six basins in the validation "
        "summary. The effective direction map is stored in the manifest, not "
        "hardcoded into the UI."
    )

with right:
    st.subheader("Stage 3 provenance")
    parameters = stage3.get("parameters") or {}
    st.write(
        {
            "Status": stage3.get("status"),
            "Created (UTC)": stage3.get("created_utc"),
            "Seed": stage3.get("seed"),
            "Model": parameters.get("model"),
            "Target": parameters.get("target"),
            "Surface grid": parameters.get("grid_res"),
            "Bootstrap draws": (parameters.get("bootstrap") or {}).get("n_boot"),
        }
    )
    st.caption(
        "Unknown in-window SRRI remains NaN and is excluded from modelling. "
        "Clustering is descriptive and does not establish a mechanism."
    )

st.divider()
st.subheader("What is deliberately excluded")
exclusions = payload.get("exclusions", [])
for item in exclusions:
    st.markdown(f"- {item}")
st.caption(
    "AFRI is deferred. SSS and cross-basin AUC are not presented as validated "
    "headline results. This is a display and claims decision; the underlying "
    "files are preserved unchanged."
)

st.divider()
st.subheader("Scientific-output integrity")
st.markdown(
    """
- The API is **read-only**: it reads CSV, JSON, and parquet files and never writes
  to `results/`.
- Missing values are returned as JSON `null` / `unknown`, never as zero.
- No scientific result is recalculated in the frontend.
- Mahanadi remains a 1,102-grid limited-AOI pilot in every view.
- Kaveri's 8 soil-moisture-incomplete grids remain excluded, not imputed.
- Recovery Memory is presented with its actual eligibility flow and separate
  within-grid, between-grid, and all-pairs designs.
- All Recovery Memory estimates are labelled associational, not causal.
    """
)

st.divider()
st.subheader("Read the source documents")
documents = payload.get("documents", [])
if documents:
    labels = [
        f"{doc.get('title')}  ·  {doc.get('stage')}/{doc.get('key')}"
        + ("" if doc.get("available") else "  (unavailable)")
        for doc in documents
    ]
    index = st.selectbox("Document", range(len(documents)), format_func=lambda i: labels[i])
    selected = documents[index]
    if not selected.get("available"):
        st.info("This document is not present in the current checkout.")
    else:
        resource = ui.api_get(f"/api/docs/{selected['stage']}/{selected['key']}")
        if ui.is_error(resource):
            ui.show_error(resource)
        else:
            st.markdown(resource.get("markdown", "Document is empty."))
else:
    st.info("No provenance documents are available.")

st.divider()
st.subheader("Reproducible startup")
st.markdown(
    """
**Single documented command**

```bash
bash scripts/start_app.sh
```

This starts the read-only API on `http://127.0.0.1:8000`, waits for a successful
health check, and then starts Streamlit on `http://127.0.0.1:8501` with
`REBOUND_API_URL` already set. To use another API address, set it explicitly:

```bash
REBOUND_API_URL=http://127.0.0.1:8000 streamlit run app/rebound_app.py
```

**Health check**

```bash
curl http://127.0.0.1:8000/api/health
```

The health payload reports Layer 0, Layer 1, Stage 3, Recovery Memory v1, and
Recovery Memory v1.1 availability. A missing result group is shown as
`unavailable`, never replaced by a placeholder.
    """
)

st.caption(
    "The API uses only the Python standard library. Streamlit and Plotly are used "
    "for presentation. No result files, manifests, or calculations are modified "
    "by running this app."
)
ui.research_footer()
