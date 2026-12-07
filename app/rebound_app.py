import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(
    page_title="REBOUND",
    layout="wide",
)

st.title("REBOUND – Recovery Fragility Intelligence System")

st.warning(
    "Historical dashboard calculations are disabled in this publication build. "
    "They depend on unvalidated historical outputs and include a frontend intervention calculation that is not the backend model."
)
st.info(
    "Open the **Corrected Phase5** page in the Streamlit sidebar for the verified, traceable Layer 0 outputs. "
    "RDI, SRRI, curvature, AFRI, validation, stability, and intervention metrics remain unavailable pending the documented scientific decisions."
)
st.stop()

# Historical interface retained below as implementation evidence only. It is not
# executed in this publication build; see app/pages/1_Corrected_Phase5.py.

BASINS = [
    "narmada",
    "mahanadi",
    "sabarmati",
    "godavari",
    "krishna",
    "kaveri"
]

basin = st.sidebar.selectbox("Select Basin", BASINS)

df = pd.read_csv("../all_basins_normalized_features.csv")
basin_df = df[df["basin"] == basin]

# ---- SIDEBAR METRICS ----

st.sidebar.markdown("### Structural Summary")
global_threshold = df["srri"].quantile(0.8)
high_rate = (
     (basin_df["srri"] > global_threshold).mean()
).mean()
st.sidebar.metric("High Fragility Rate", f"{high_rate:.2f}")


# Load Structural Stability
sss_df = pd.read_csv("../analysis/core/structural_stability_summary.csv")
sss_value = sss_df[sss_df["basin"] == basin]["SSS"].values[0]
st.sidebar.metric("Structural Stability (SSS)", f"{sss_value:.3f}")

# Load Intervention Elasticity
elastic_df = pd.read_csv("../analysis/intervention/intervention_elasticity_summary.csv")
basin_elastic = elastic_df[elastic_df["basin"] == basin].iloc[0]

st.sidebar.metric(
    "Intervention Escape Rate",
    f"{basin_elastic['escape_rate']:.2f}"
)

st.sidebar.metric(
    "Leverage Score",
    f"{basin_elastic['leverage_score']:.2f}"
)

ml_df = pd.read_csv("../analysis/ml/cross_basin_ml_summary.csv")
auc_value = ml_df[ml_df["test_basin"] == basin]["auc"].values[0]
st.sidebar.metric("Cross-Basin AUC", f"{auc_value:.3f}")

tab1, tab2, tab3, tab4, tab5= st.tabs([
    "Recovery Intelligence",
    "Fragility Geometry",
    "Stability & Validation",
    "Intervention Simulator",
    "Cross-Basin Structural Comparison"

])

with tab1:

    st.subheader("Layer 0 – Recovery Debt Over Time")

    ts = pd.read_csv(
        f"../data/processed/{basin}/grid_recovery_full.csv",
        parse_dates=["date"]
    )

    monthly = (
        ts.groupby(pd.Grouper(key="date", freq="ME"))
        .agg({
            "rdi_ndvi": "mean",
            "rdi_lst": "mean",
            "rdi_sm": "mean"
        })
        .reset_index()
    )

    monthly["srri"] = (
        monthly["rdi_ndvi"] +
        monthly["rdi_lst"] +
        monthly["rdi_sm"]
    ) / 3

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=monthly["date"],
        y=monthly["rdi_ndvi"],
        name="RDI NDVI"
    ))

    fig.add_trace(go.Scatter(
        x=monthly["date"],
        y=monthly["rdi_lst"],
        name="RDI LST"
    ))

    fig.add_trace(go.Scatter(
        x=monthly["date"],
        y=monthly["rdi_sm"],
        name="RDI SM"
    ))

    fig.add_trace(go.Scatter(
        x=monthly["date"],
        y=monthly["srri"],
        name="SRRI",
        line=dict(width=4)
    ))

    st.plotly_chart(fig, use_container_width=True)



with tab2:

    st.subheader("Nonlinear Fragility Geometry")

    surface_path = f"../analysis/core/surface_{basin}.csv"
    metrics_path = "../analysis/core/fragility_geometry_metrics.csv"

    surface = pd.read_csv(surface_path)
    metrics = pd.read_csv(metrics_path)

    basin_metrics = metrics[metrics["basin"] == basin].iloc[0]

    curvature = basin_metrics["curvature_strength"]
    interaction = basin_metrics["interaction_strength"]

    # --- Relative Ranking Thresholds ---
    low_th = metrics["curvature_strength"].quantile(0.33)
    high_th = metrics["curvature_strength"].quantile(0.66)

    col1, col2 = st.columns([3,1])

    with col1:
        fig = px.imshow(
            surface.values,
            origin="lower",
            aspect="auto",
            color_continuous_scale="inferno"
        )

        fig.update_layout(
            xaxis_title="NDVI Percentile",
            yaxis_title="Soil Moisture Percentile",
            title="Predicted Systemic Fragility Surface"
        )

        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.metric("Curvature Strength", f"{curvature:.4f}")
        st.metric("Interaction Strength", f"{interaction:.4f}")

        st.markdown("### Structural Interpretation")

        if curvature < low_th:
            st.success(
                "This basin exhibits predominantly linear fragility response."
            )
        elif curvature < high_th:
            st.info(
                "This basin shows moderate nonlinear amplification."
            )
        else:
            st.warning(
                "This basin demonstrates strong nonlinear tipping behavior."
            )

        if interaction > metrics["interaction_strength"].median():
            st.warning(
                "Compound interaction effects are structurally significant."
            )
        else:
            st.info(
                "Compound interaction effects remain limited."
            )

with tab3:

    import plotly.express as px
    import plotly.graph_objects as go
    import pandas as pd
    import numpy as np
    from scipy.stats import pearsonr

    st.header("Validation & Structural Stability")

    # ============================================================
    # LOAD DATA
    # ============================================================

    spi_data = pd.read_csv("../analysis/ml/spi_ml_dataset.csv")
    spi_data["date"] = pd.to_datetime(spi_data["date"])

    basin_spi = spi_data[spi_data["basin"] == basin].copy()
    basin_spi = basin_spi.sort_values("date")

    # ============================================================
    # 1️⃣ MULTI-SCALE CORRELATION + SIGNIFICANCE
    # ============================================================

    st.subheader("External Validation – SRRI vs IMD SPI")

    corr_results = {}

    for scale in ["spi_3", "spi_6", "spi_12"]:
        corr, pval = pearsonr(
            basin_spi["srri"].fillna(0),
            basin_spi[scale].fillna(0)
        )
        corr_results[scale] = (corr, pval)

    col1, col2, col3 = st.columns(3)

    col1.metric("Corr (SPI-3)", f"{corr_results['spi_3'][0]:.3f}")
    col2.metric("Corr (SPI-6)", f"{corr_results['spi_6'][0]:.3f}")
    col3.metric("Corr (SPI-12)", f"{corr_results['spi_12'][0]:.3f}")

    st.caption("P-values: "
               f"SPI-3: {corr_results['spi_3'][1]:.4f} | "
               f"SPI-6: {corr_results['spi_6'][1]:.4f} | "
               f"SPI-12: {corr_results['spi_12'][1]:.4f}")

    st.markdown("""
    SPI represents meteorological drought derived from rainfall anomalies.
    SRRI represents ecological recovery fragility.
    Correlation tests structural alignment — not direct drought intensity mapping.
    """)

    st.markdown("---")

    # ============================================================
# VARIANCE EXPLAINED
# ============================================================

    r2_spi6 = corr_results["spi_6"][0] ** 2

    st.metric("Variance Explained (R² - SPI-6)", f"{r2_spi6:.3f}")

    st.markdown("""
R² quantifies the proportion of ecological fragility variance
structurally aligned with meteorological forcing.
""")


    # ============================================================
# BOOTSTRAP CONFIDENCE INTERVAL
# ============================================================

    boot_corrs = []

    for i in range(500):
       sample = basin_spi.sample(frac=1, replace=True)
       corr_sample = sample["srri"].corr(sample["spi_6"])
       boot_corrs.append(corr_sample)

    ci_lower = np.percentile(boot_corrs, 2.5)
    ci_upper = np.percentile(boot_corrs, 97.5)

    st.caption(f"Bootstrap 95% CI (SPI-6): [{ci_lower:.3f}, {ci_upper:.3f}]")
    # ============================================================
    # 2️⃣ NORMALIZED TEMPORAL ALIGNMENT
    # ============================================================

    st.subheader("Temporal Alignment (Normalized Indices)")

    srri_norm = (
        basin_spi["srri"] - basin_spi["srri"].mean()
    ) / basin_spi["srri"].std()

    spi_norm = (
        basin_spi["spi_6"] - basin_spi["spi_6"].mean()
    ) / basin_spi["spi_6"].std()

    fig_ts = go.Figure()

    fig_ts.add_trace(go.Scatter(
        x=basin_spi["date"],
        y=srri_norm,
        mode="lines",
        name="SRRI (Normalized)"
    ))

    fig_ts.add_trace(go.Scatter(
        x=basin_spi["date"],
        y=spi_norm,
        mode="lines",
        name="SPI-6 (Normalized)",
        line=dict(dash="dash")
    ))

    fig_ts.update_layout(
        height=450,
        xaxis_title="Time",
        yaxis_title="Z-Score",
        title="SRRI vs SPI-6 (Standardized Comparison)"
    )

    st.plotly_chart(fig_ts, use_container_width=True)

    st.markdown("""
    Standardization enables direct structural comparison between meteorological forcing
    and ecological fragility dynamics.
    """)

    st.markdown("---")

    # ============================================================
    # 3️⃣ LAG RESPONSE ANALYSIS
    # ============================================================

    st.subheader("Lag Response Analysis")

    lag_results = []

    for lag in range(0, 7):
        shifted_spi = basin_spi["spi_6"].shift(lag)
        corr = basin_spi["srri"].corr(shifted_spi)
        lag_results.append((lag, corr))

    lag_df = pd.DataFrame(lag_results, columns=["Lag", "Correlation"])

    fig_lag = px.line(
        lag_df,
        x="Lag",
        y="Correlation",
        markers=True,
        title="SRRI Response to SPI Lag (Months)"
    )

    st.plotly_chart(fig_lag, use_container_width=True)

    best_lag = lag_df.iloc[lag_df["Correlation"].abs().idxmax()]

    st.info(f"Strongest structural response observed at lag = {int(best_lag['Lag'])} months.")

    st.markdown("---")

    # ============================================================
    # 4️⃣ SEVERE DROUGHT STRUCTURAL SEPARATION
    # ============================================================

    st.subheader("Severe Drought Structural Separation")

    severe = basin_spi[basin_spi["spi_severe"] == 1]
    non_severe = basin_spi[basin_spi["spi_severe"] == 0]

    mean_severe = severe["srri"].mean()
    mean_non_severe = non_severe["srri"].mean()

    col4, col5 = st.columns(2)

    col4.metric("Mean SRRI (Severe Months)", f"{mean_severe:.3f}")
    col5.metric("Mean SRRI (Non-Severe Months)", f"{mean_non_severe:.3f}")

    if mean_severe > mean_non_severe:
        st.success("Fragility elevates during severe drought periods.")
    else:
        st.warning("Fragility peaks outside peak drought — indicating recovery instability dynamics.")

    st.markdown("---")

    # ============================================================
    # 5️⃣ STRUCTURAL STABILITY (MODEL ROBUSTNESS)
    # ============================================================

    st.subheader("Structural Stability Under Perturbation")

    sss_df = pd.read_csv("../analysis/core/structural_stability_summary.csv")
    sss_value = sss_df[sss_df["basin"] == basin]["SSS"].values[0]

    st.metric("Structural Stability Score (SSS)", f"{sss_value:.3f}")

    if sss_value > 0.97:
        st.success("Extremely robust classification under noise.")
    elif sss_value > 0.95:
        st.info("High stability under perturbation.")
    else:
        st.warning("Moderate sensitivity to indicator perturbation.")

    st.markdown("""
    SSS quantifies classification flip rate under Gaussian perturbation.
    High SSS indicates structural resilience of the system.
    """)

    st.markdown("---")

    # ============================================================
    # 6️⃣ CROSS-BASIN VALIDATION SUMMARY
    # ============================================================

    st.subheader("Cross-Basin Validation Overview")

    basin_summary = []

    for b in spi_data["basin"].unique():
        sub = spi_data[spi_data["basin"] == b]
        corr_val = sub["srri"].corr(sub["spi_6"])
        sss_val = sss_df[sss_df["basin"] == b]["SSS"].values[0]

        basin_summary.append((b, corr_val, sss_val))

    summary_df = pd.DataFrame(
        basin_summary,
        columns=["Basin", "SPI-6 Correlation", "SSS"]
    )

    st.dataframe(summary_df)

    fig_compare = px.scatter(
        summary_df,
        x="SPI-6 Correlation",
        y="SSS",
        text="Basin",
        title="Cross-Basin Structural Validation Landscape"
    )

    st.plotly_chart(fig_compare, use_container_width=True)

    st.markdown("""
    This cross-basin panel demonstrates structural generalization.
    High SSS combined with non-zero climatic alignment indicates robust system behavior.
    """)

    st.markdown("---")

    # ============================================================
    # 7️⃣ GROUND TRUTH EXPLANATION
    # ============================================================

    st.subheader("Ground Truth Framework")

    st.markdown("""
    Validation uses external IMD Standardized Precipitation Index (SPI)
    as independent meteorological forcing.

    Ground truth components:
    • Multi-scale SPI (3, 6, 12 months)
    • Severe drought classification
    • Structural perturbation robustness (SSS)

    The system is not trained on SPI.
    It is validated against SPI.
    This prevents circular reasoning.
    """)

with tab4:

    import plotly.express as px

    st.header("Intervention Simulator – Structural Elasticity + Hotspot Mapping")

    geometry_df = pd.read_csv("../analysis/core/fragility_geometry_metrics.csv")
    elastic_df = pd.read_csv("../analysis/intervention/intervention_elasticity_summary.csv")

    geo = geometry_df[geometry_df["basin"] == basin].iloc[0]
    elastic = elastic_df[elastic_df["basin"] == basin].iloc[0]

    curvature = geo["curvature_strength"]
    leverage_score = elastic["leverage_score"]

    st.subheader("Policy Input Controls")

    ndvi_reduction = st.slider("NDVI Debt Reduction (%)", 0, 50, 20)
    sm_reduction = st.slider("Soil Moisture Debt Reduction (%)", 0, 50, 20)

    ndvi_factor = ndvi_reduction / 100
    sm_factor = sm_reduction / 100

    basin_df = df[df["basin"] == basin].copy()

    basin_df["srri_simulated"] = basin_df["srri"] * (
        1 - (0.6 * ndvi_factor + 0.4 * sm_factor)
    )

    threshold = basin_df["srri"].quantile(0.80)

    baseline_high = (basin_df["srri"] >= threshold).mean()
    post_high = (basin_df["srri_simulated"] >= threshold).mean()

    escape = baseline_high - post_high

    col1, col2, col3 = st.columns(3)
    col1.metric("Baseline High Fragility Share", f"{baseline_high:.2f}")
    col2.metric("Post-Intervention Share", f"{post_high:.2f}")
    col3.metric("Escape Rate (Simulated)", f"{escape:.2f}")

    st.markdown("---")

    st.markdown("## Spatial Fragility Hotspots")

    grid_full = pd.read_csv(f"../data/processed/{basin}/grid_recovery_full.csv")

    grid_summary = (
        grid_full.groupby("grid_id")
        .agg({
            "lat": "mean",
            "lon": "mean"
        })
        .reset_index()
    )

    grid_summary = grid_summary.merge(
        basin_df[["grid_id", "srri"]],
        on="grid_id"
    )

    grid_summary["leverage_proxy"] = grid_summary["srri"] * curvature

    top_hotspots = grid_summary.sort_values("srri", ascending=False).head(30)

    fig = px.scatter_mapbox(
        top_hotspots,
        lat="lat",
        lon="lon",
        size="srri",
        color="srri",
        zoom=6,
        mapbox_style="carto-positron",
        title="Top 30 Fragility Hotspots"
    )

    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### High-Leverage Intervention Zones")



    top_leverage = grid_summary.sort_values(
    "leverage_proxy", ascending=False
    ).head(20).copy()

    top_leverage["Rank"] = range(1, len(top_leverage) + 1)

# ------------------------------------------------------------
# MAP HIGH LEVERAGE ZONES
# ------------------------------------------------------------

    fig_leverage = px.scatter_mapbox(
    top_leverage,
    lat="lat",
    lon="lon",
    size="leverage_proxy",
    color="leverage_proxy",
    color_continuous_scale="viridis",
    zoom=6,
    mapbox_style="carto-positron",
    title="Top 20 High-Leverage Intervention Zones"
)

    st.plotly_chart(fig_leverage, use_container_width=True)

# ------------------------------------------------------------
# TABLE VIEW
# ------------------------------------------------------------

    st.dataframe(
    top_leverage[[
        "Rank",
        "grid_id",
        "lat",
        "lon",
        "srri",
        "leverage_proxy"
    ]]
)

    st.markdown("""
High-leverage zones are spatial locations where systemic fragility
and nonlinear sensitivity intersect. Targeted ecological investment
in these areas is expected to yield disproportionate structural resilience gains.
""")


with tab5:

    st.subheader("Cross-Basin Structural Comparison")

    sss_df = pd.read_csv("../analysis/core/structural_stability_summary.csv")
    geometry_df = pd.read_csv("../analysis/core/fragility_geometry_metrics.csv")
    elastic_df = pd.read_csv("../analysis/intervention/intervention_elasticity_summary.csv")

    merged = (
        sss_df
        .merge(geometry_df, on="basin")
        .merge(elastic_df, on="basin")
    )

    st.dataframe(merged)

    fig = px.scatter(
        merged,
        x="curvature_strength",
        y="escape_rate",
        size="SSS",
        color="basin",
        title="Nonlinearity vs Intervention Elasticity"
    )

    merged["nonlinearity_rank"] = merged["curvature_strength"].rank(ascending=False)

    st.bar_chart(
    merged.set_index("basin")["curvature_strength"]
)

    st.plotly_chart(fig, use_container_width=True)
