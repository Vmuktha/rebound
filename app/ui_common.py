"""Shared, read-only helpers for the REBOUND Streamlit research frontend.

The frontend never recomputes science. Every number it shows comes from the
HTTP API, which in turn reads the immutable result files. When the API or a
result is unavailable this module returns an honest, visible error instead of a
placeholder value.
"""

from __future__ import annotations

import os

import pandas as pd
import requests
import streamlit as st

DEFAULT_API = "http://127.0.0.1:8000"
API_URL = os.environ.get("REBOUND_API_URL", DEFAULT_API).rstrip("/")

BASINS = ["godavari", "kaveri", "krishna", "narmada", "sabarmati", "mahanadi"]
BASIN_LABELS = {
    "godavari": "Godavari",
    "kaveri": "Kaveri",
    "krishna": "Krishna",
    "narmada": "Narmada",
    "sabarmati": "Sabarmati",
    "mahanadi": "Mahanadi (pilot)",
}
COVERAGE_LABEL = {
    "available-data": "available-data",
    "limited-AOI pilot": "limited-AOI pilot",
}


@st.cache_data(ttl=30, show_spinner=False)
def api_get(path: str) -> dict:
    """Return parsed JSON or a dict carrying a visible ``__error__``."""
    url = f"{API_URL}{path}"
    try:
        response = requests.get(url, timeout=90)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.ConnectionError as exc:
        return {
            "__error__": (
                f"Cannot reach the REBOUND API at {API_URL}. Start it with "
                "`bash scripts/start_app.sh` (which starts both the API and this app). "
                f"Details: {exc}"
            ),
            "__url__": url,
        }
    except Exception as exc:  # noqa: BLE001 - shown to the user verbatim
        return {"__error__": f"{type(exc).__name__}: {exc}", "__url__": url}


def is_error(payload) -> bool:
    return isinstance(payload, dict) and "__error__" in payload


def show_error(payload: dict, message: str | None = None) -> None:
    st.error(message or payload.get("__error__", "The REBOUND API returned an error."))
    if payload.get("__url__"):
        st.caption(f"Requested: `{payload['__url__']}`")


def health() -> dict:
    return api_get("/api/health")


def require_health(required: tuple[str, ...] = ("layer0", "layer1", "stage3")) -> dict:
    payload = health()
    if is_error(payload):
        show_error(payload)
        st.info(
            "The dashboard is deliberately non-fabricating: it will not render "
            "placeholder scientific values when the backend is unavailable."
        )
        st.stop()
    missing = [key for key in required if not payload.get("stages", {}).get(key)]
    if missing:
        st.warning(
            "These result groups are currently unavailable: "
            + ", ".join(f"`{key}`" for key in missing)
            + ". Affected panels will say so rather than inventing values."
        )
    return payload


def fmt_int(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "unknown"
    try:
        return f"{int(round(float(value))):,}"
    except (TypeError, ValueError):
        return "unknown"


def fmt_num(value, digits: int = 3) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "unknown"
    try:
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return "unknown"


def fmt_pct(value, digits: int = 1) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "unknown"
    try:
        return f"{100.0 * float(value):.{digits}f}%"
    except (TypeError, ValueError):
        return "unknown"


def fmt_signed(value, digits: int = 3) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "unknown"
    try:
        return f"{float(value):+.{digits}f}"
    except (TypeError, ValueError):
        return "unknown"


def short_hash(value) -> str:
    if not value:
        return "n/a"
    text = str(value)
    return text[:12] + "…" if len(text) > 12 else text


def dataframe(rows, **kwargs):
    frame = pd.DataFrame(rows or [])
    st.dataframe(frame, use_container_width=True, hide_index=True, **kwargs)
    return frame


def sidebar_api_status() -> None:
    payload = health()
    st.sidebar.markdown("### Backend status")
    if is_error(payload):
        st.sidebar.error("API unreachable")
        st.sidebar.caption(f"`{API_URL}`")
    else:
        stages = payload.get("stages", {})
        label = {
            "layer0": "Layer 0",
            "layer1": "Layer 1",
            "stage3": "Stage 3",
            "recovery_memory": "Recovery v1",
            "recovery_memory_v1_1": "Recovery v1.1",
        }
        for key, name in label.items():
            mark = "✅" if stages.get(key) else "⚠️"
            st.sidebar.caption(f"{mark} {name}")
        st.sidebar.caption(f"`{API_URL}`")


def coverage_chip(coverage: str) -> str:
    return "⚠️ limited-AOI pilot" if coverage == "limited-AOI pilot" else "available-data"


def research_footer() -> None:
    st.caption(
        "REBOUND research frontend · read-only · all estimates are associational · "
        "Mahanadi is a limited-AOI pilot · missing values remain unknown"
    )
