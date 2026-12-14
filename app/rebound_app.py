"""REBOUND research frontend — entrypoint and navigation.

Run the whole stack with the single documented command:

    bash scripts/start_app.sh

or run the two processes yourself:

    python -m rebound.api.server --port 8000
    REBOUND_API_URL=http://127.0.0.1:8000 streamlit run app/rebound_app.py
"""

from __future__ import annotations

import streamlit as st

import ui_common as ui

st.set_page_config(
    page_title="REBOUND Research",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

pages = {
    "Start here": [
        st.Page("views/overview.py", title="REBOUND overview", icon="🌍", default=True),
    ],
    "Data layers": [
        st.Page("views/layer0.py", title="Layer 0 · stress detection", icon="🛰️"),
        st.Page("views/layer1.py", title="Layer 1 · recovery dynamics", icon="📈"),
        st.Page("views/stage3.py", title="Stage 3 · fragility regimes", icon="🧭"),
    ],
    "Recovery Memory": [
        st.Page("views/recovery_memory.py", title="Recovery Memory", icon="🔁"),
        st.Page(
            "pages/2_Twin_Event_Inspector.py",
            title="Twin Event Inspector",
            icon="🔎",
        ),
    ],
    "Reference": [
        st.Page("views/methodology.py", title="Methodology & provenance", icon="📚"),
    ],
}

st.sidebar.title("REBOUND")
st.sidebar.caption(
    "Corrected six-basin recovery dynamics and fragility research. "
    "Read-only; no scientific value is recomputed or imputed."
)
st.sidebar.divider()
ui.sidebar_api_status()

navigation = st.navigation(pages, position="sidebar")
navigation.run()
