"""Recovery Memory — matched twin droughts, patterns, and v1.1 adjudication."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import ui_common as ui

ui.require_health(required=("recovery_memory", "recovery_memory_v1_1"))

st.title("Recovery Memory — matched twin droughts")
st.caption(
    "Sources: `results/research_extensions/recovery_memory/implementation_v1/` "
    "and `implementation_v1_1/`. v1.1 is a read-only adjudication of v1; it does "
    "not re-run matching or modify v1."
)

v1 = ui.api_get("/api/recovery-memory/v1")
v1_1 = ui.api_get("/api/recovery-memory/v1_1")
if ui.is_error(v1):
    ui.show_error(v1)
    st.stop()
if ui.is_error(v1_1):
    ui.show_error(v1_1)
    st.stop()

summary = v1.get("summary", {})
tables = v1.get("tables", {})
tables_11 = v1_1.get("tables", {})

top = st.columns(6)
top[0].metric("Grid events", ui.fmt_int(summary.get("events_total")))
top[1].metric("Assessable", ui.fmt_int((tables.get("sample_flow") or [{}])[-1].get("assessable") if tables.get("sample_flow") else None))
top[2].metric("Eligible", ui.fmt_int(summary.get("eligible")))
top[3].metric("D1 (prior non-recovery)", ui.fmt_int(summary.get("D1")))
top[4].metric("D0 (prior recovery)", ui.fmt_int(summary.get("D0")))
top[5].metric("All-three recovery", ui.fmt_int(summary.get("all3")))

st.info(
    "All estimates are **associational**. D1 means the prior event did not show "
    "NDVI recovery; D0 means it did. The matched designs answer different "
    "questions and are not interchangeable. No causal or mechanistic claim is made."
)

tabs = st.tabs(
    [
        "Eligibility & sample",
        "Eight recovery patterns",
        "Matched designs",
        "Within-grid adjustment",
        "Spatial vs longitudinal",
        "Robustness & placebos",
        "Documents",
    ]
)

# ---------------------------------------------------------------------------
# Eligibility and sample
# ---------------------------------------------------------------------------
with tabs[0]:
    st.subheader("Eligibility flow")
    flow = pd.DataFrame(tables.get("sample_flow", []))
    pooled = flow[flow["basin"] == "POOLED"] if not flow.empty else pd.DataFrame()
    if not pooled.empty:
        row = pooled.iloc[0]
        funnel = go.Figure(
            go.Funnel(
                y=[
                    "Grid events",
                    "Assessable events",
                    "Prior state known",
                    "Eligible events",
                    "All-three recovery times",
                ],
                x=[
                    row.get("grid_events"),
                    row.get("assessable"),
                    row.get("prior_known"),
                    row.get("eligible"),
                    row.get("all3_recovery_time"),
                ],
                textinfo="value+percent initial",
                marker=dict(color=["#4c78a8", "#5b8db8", "#7aa6c8", "#2e7d32", "#8d6e63"]),
            )
        )
        funnel.update_layout(height=430, title="Pooled eligibility funnel")
        st.plotly_chart(funnel, use_container_width=True)
        st.caption(
            "Eligible events require a known prior inherited state and an "
            "assessable current outcome. The 7,137 all-three events are the "
            "`all_recovered` pattern, not a separate eight-pattern denominator."
        )

    if not flow.empty:
        st.markdown("**Basin-level sample flow**")
        st.dataframe(flow, use_container_width=True, hide_index=True)
        st.caption(
            "Mahanadi contributes 454 eligible events (31 D1) and is a 1,102-grid "
            "limited-AOI pilot. Kaveri's coverage note records the 8 excluded "
            "soil-moisture-incomplete grids."
        )

    reconciliation = pd.DataFrame(tables.get("feasibility_reconciliation", []))
    if not reconciliation.empty:
        st.markdown("**Feasibility reconciliation**")
        st.dataframe(reconciliation, use_container_width=True, hide_index=True)
        st.caption(
            "These quantities reproduce the approved feasibility package exactly. "
            "`match` is a verification flag, not a new scientific result."
        )

    atlas = pd.DataFrame(tables.get("basin_atlas", []))
    if not atlas.empty:
        st.markdown("**Basin atlas: crude recovery history**")
        columns = [
            "basin",
            "coverage",
            "grids",
            "events",
            "eligible_events",
            "recovered_history",
            "unresolved_history",
            "unknown_history",
            "within_grid_pairs",
            "within_grids",
            "between_grid_pairs",
            "ndvi_completion_D1",
            "ndvi_completion_D0",
        ]
        columns = [column for column in columns if column in atlas.columns]
        st.dataframe(atlas[columns], use_container_width=True, hide_index=True)
        st.caption(
            "Crude D1/D0 completion is unmatched and descriptive. It is not an "
            "adjusted or causal contrast."
        )

# ---------------------------------------------------------------------------
# Eight patterns
# ---------------------------------------------------------------------------
with tabs[1]:
    st.subheader("Eight mutually exclusive recovery patterns")
    patterns = pd.DataFrame(tables_11.get("recovery_ordering_patterns", []))
    pooled_patterns = patterns[patterns["basin"] == "POOLED"] if not patterns.empty else pd.DataFrame()
    if not pooled_patterns.empty:
        view = pooled_patterns[
            [
                "pattern_label",
                "n",
                "pct_of_eligible",
                "pct_ci_low",
                "pct_ci_high",
                "n_D1",
                "n_D0",
                "risk_difference_D1_minus_D0",
                "risk_difference_ci_low",
                "risk_difference_ci_high",
                "rrr_vs_all_recovered_D1_vs_D0",
                "rrr_ci_low",
                "rrr_ci_high",
            ]
        ].rename(
            columns={
                "pattern_label": "Pattern",
                "n": "n",
                "pct_of_eligible": "Share of 13,123",
                "pct_ci_low": "Share CI low",
                "pct_ci_high": "Share CI high",
                "n_D1": "D1",
                "n_D0": "D0",
                "risk_difference_D1_minus_D0": "RD (D1−D0)",
                "risk_difference_ci_low": "RD CI low",
                "risk_difference_ci_high": "RD CI high",
                "rrr_vs_all_recovered_D1_vs_D0": "RRR vs all-recovered",
                "rrr_ci_low": "RRR CI low",
                "rrr_ci_high": "RRR CI high",
            }
        )
        st.dataframe(view, use_container_width=True, hide_index=True)
        st.caption(
            "Patterns are operational descriptions of three binary recovery "
            "outcomes. They do not identify a mechanism. Intervals resample grids."
        )

        chart = pooled_patterns.copy()
        chart["share_pct"] = 100 * chart["pct_of_eligible"]
        fig = px.bar(
            chart,
            x="pattern_label",
            y="share_pct",
            labels={"pattern_label": "Pattern", "share_pct": "Share of eligible events (%)"},
            title="Pooled recovery-pattern shares (denominator = 13,123)",
            color="share_pct",
            color_continuous_scale="teal",
        )
        fig.update_layout(height=420, coloraxis_showscale=False)
        st.plotly_chart(fig, use_container_width=True)

    denominator = pd.DataFrame(tables_11.get("pattern_denominator_reconciliation", []))
    if not denominator.empty:
        st.markdown("**Denominator reconciliation**")
        st.dataframe(denominator, use_container_width=True, hide_index=True)

    multinomial = pd.DataFrame(tables_11.get("pattern_d_multinomial", []))
    if not multinomial.empty:
        st.markdown("**D association with pattern (multinomial, reference = all recovered)**")
        multinomial = multinomial.rename(
            columns={
                "pattern_vs_all_recovered": "Pattern vs all recovered",
                "odds_ratio": "OR",
                "ci_low_odds_ratio": "OR CI low",
                "ci_high_odds_ratio": "OR CI high",
                "n": "n events",
                "n_clusters": "Grid clusters",
                "converged": "Converged",
            }
        )
        st.dataframe(multinomial, use_container_width=True, hide_index=True)
        st.caption(
            "ORs are identified contrasts relative to all-three recovery, adjusted "
            "for S, D×S, and basin fixed effects with grid-clustered uncertainty. "
            "They are descriptive, not a causal pathway."
        )

    ordering = pd.DataFrame(tables_11.get("all_three_ordering_summary", []))
    if not ordering.empty:
        st.markdown("**Recovery ordering among the 7,137 all-three events**")
        ordering = ordering.rename(
            columns={
                "summary": "Summary",
                "n": "n",
                "denominator_all3": "Denominator",
                "pct": "Share",
            }
        )
        st.dataframe(ordering[["Summary", "n", "Denominator", "Share"]], use_container_width=True, hide_index=True)
        st.caption(
            "Ordering uses integer recovery months 2–6. Ties are common; the "
            "ordering is descriptive and does not imply a mechanism."
        )

# ---------------------------------------------------------------------------
# Matched designs
# ---------------------------------------------------------------------------
with tabs[2]:
    st.subheader("Matched designs are separate estimands")
    decomposition = pd.DataFrame(tables_11.get("spatial_longitudinal_decomposition", []))
    if not decomposition.empty:
        view = decomposition[
            [
                "estimand",
                "analysis_set",
                "n_events",
                "n_pairs",
                "risk_difference",
                "ci_low",
                "ci_high",
                "p_value",
            ]
        ].rename(
            columns={
                "estimand": "Estimand",
                "analysis_set": "Analysis set",
                "n_events": "Events",
                "n_pairs": "Pairs",
                "risk_difference": "RD",
                "ci_low": "RD CI low",
                "ci_high": "RD CI high",
                "p_value": "p",
            }
        )
        st.dataframe(view, use_container_width=True, hide_index=True)

        forest = decomposition.copy()
        forest["label"] = forest["analysis_set"] + " · " + forest["estimand"].str.slice(0, 42)
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=forest["risk_difference"],
                y=forest["label"],
                mode="markers",
                marker=dict(size=10, color="#2e6f95"),
                error_x=dict(
                    type="data",
                    symmetric=False,
                    array=forest["ci_high"] - forest["risk_difference"],
                    arrayminus=forest["risk_difference"] - forest["ci_low"],
                ),
                hovertemplate="RD %{x:.3f}<extra></extra>",
            )
        )
        fig.add_vline(x=0, line_dash="dot", line_color="#777777")
        fig.update_layout(
            height=420,
            title="Risk difference and 95% interval by design",
            xaxis_title="Risk difference (exposed − control)",
            yaxis_title="",
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "The sign depends on the design and estimand. This is a "
            "design-sensitivity result, not evidence of spatial heterogeneity or "
            "a single homogeneous effect."
        )

    matching = pd.DataFrame(tables.get("matching_counts", []))
    if not matching.empty:
        st.markdown("**Pair counts by basin and matching set**")
        columns = [
            "basin",
            "eligible_events",
            "D1_events",
            "D0_events",
            "within_pairs",
            "within_unique_exposed_grids",
            "between_pairs",
            "between_unmatched_D1",
            "between_matched_pct_D1",
        ]
        columns = [column for column in columns if column in matching.columns]
        st.dataframe(matching[columns], use_container_width=True, hide_index=True)
        st.caption(
            "Within-grid pairs compare two events in the same location. Between-grid "
            "pairs compare different locations in the same basin. The all-pairs set "
            "is dominated by between-grid pairs."
        )

# ---------------------------------------------------------------------------
# Within-grid adjustment
# ---------------------------------------------------------------------------
with tabs[3]:
    st.subheader("Within-grid matched association and adjustment ladder")
    adjustment = pd.DataFrame(tables_11.get("within_grid_adjustment", []))
    if not adjustment.empty:
        view = adjustment[
            [
                "model_label",
                "n_pairs",
                "n_events",
                "n_unique_exposed_grids",
                "n_discordant_pairs",
                "exposed_completion",
                "control_completion",
                "risk_difference",
                "ci_low",
                "ci_high",
                "p_value",
                "conditional_logit_or",
                "conditional_logit_ci_low",
                "conditional_logit_ci_high",
                "max_abs_smd_matched_sample",
            ]
        ].rename(
            columns={
                "model_label": "Model",
                "n_pairs": "Pairs",
                "n_events": "Events",
                "n_unique_exposed_grids": "Exposed grids",
                "n_discordant_pairs": "Discordant pairs",
                "exposed_completion": "Exposed completion",
                "control_completion": "Control completion",
                "risk_difference": "RD",
                "ci_low": "RD CI low",
                "ci_high": "RD CI high",
                "p_value": "p",
                "conditional_logit_or": "Conditional OR",
                "conditional_logit_ci_low": "OR CI low",
                "conditional_logit_ci_high": "OR CI high",
                "max_abs_smd_matched_sample": "Max abs SMD",
            }
        )
        st.dataframe(view, use_container_width=True, hide_index=True)
        st.caption(
            "M0 is unadjusted. M1 adds duration, year, severity, and season; M2 "
            "adds the inter-event gap; M3 adds pre-event observation coverage. "
            "Intervals are exposed-grid percentile bootstrap intervals (2,000 draws, "
            "seed 20261211). The conditional OR is a secondary check on 141 "
            "discordant pairs and is not directly comparable to the RD."
        )

        chart = adjustment.copy()
        chart["model_short"] = chart["model_label"].str.extract(r"(M\d)")[0].fillna(chart["model_label"])
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=chart["model_short"],
                y=chart["risk_difference"],
                mode="markers+lines",
                marker=dict(size=10, color="#2e7d32"),
                line=dict(width=2, color="#2e7d32"),
                error_y=dict(
                    type="data",
                    symmetric=False,
                    array=chart["ci_high"] - chart["risk_difference"],
                    arrayminus=chart["risk_difference"] - chart["ci_low"],
                ),
                hovertemplate="RD %{y:.3f}<extra></extra>",
            )
        )
        fig.add_hline(y=0, line_dash="dot", line_color="#777777")
        fig.update_layout(
            height=390,
            title="Within-grid RD is not attenuated by the measured adjustment ladder",
            yaxis_title="Risk difference",
            xaxis_title="Model",
        )
        st.plotly_chart(fig, use_container_width=True)

        st.markdown(
            "**Defensible statement.** Among same-grid matched event pairs, prior "
            "NDVI non-recovery is associated with about 22 percentage points higher "
            "subsequent NDVI completion. The association is not attenuated by the "
            "measured adjustment ladder, but the matched sample is unbalanced and "
            "vulnerable to unmeasured time-varying confounding. It is **not** a "
            "causal effect."
        )

    diagnostics = pd.DataFrame(tables_11.get("within_grid_model_diagnostics", []))
    if not diagnostics.empty:
        with st.expander("Model diagnostics and covariate overlap"):
            st.dataframe(diagnostics, use_container_width=True, hide_index=True)
            overlap = pd.DataFrame(tables_11.get("within_grid_covariate_overlap", []))
            if not overlap.empty:
                st.markdown("**Within-pair covariate overlap (363 pairs)**")
                st.dataframe(overlap, use_container_width=True, hide_index=True)
                st.caption(
                    "The maximum absolute SMD remains 0.175. Adjustment changes the "
                    "D estimate only slightly; it does not rebalance the sample."
                )

    verification = pd.DataFrame(tables_11.get("within_grid_pair_verification", []))
    if not verification.empty:
        with st.expander("Exact 363-pair reconstruction checks"):
            st.dataframe(verification, use_container_width=True, hide_index=True)
            st.caption(
                "All checks match. The pairs are reconstructed from frozen v1 event "
                "records; v1 itself is not modified."
            )

    sensitivity = pd.DataFrame(tables_11.get("sensitivity_decomposition", []))
    if not sensitivity.empty:
        st.markdown("**Sensitivity sets are between-grid redesigns**")
        model0 = sensitivity[sensitivity["model"] == "Model 0"].copy()
        model0 = model0[
            [
                "analysis_set",
                "n_pairs",
                "n_events",
                "risk_difference",
                "ci_low",
                "ci_high",
                "p_value",
                "max_abs_smd_matched_sample",
            ]
        ].rename(
            columns={
                "analysis_set": "Set",
                "n_pairs": "Pairs",
                "n_events": "Events",
                "risk_difference": "RD",
                "ci_low": "RD CI low",
                "ci_high": "RD CI high",
                "p_value": "p",
                "max_abs_smd_matched_sample": "Max abs SMD",
            }
        )
        st.dataframe(model0, use_container_width=True, hide_index=True)
        st.caption(
            "The 0.50 SD caliper and 1:3 replacement sets are between-grid "
            "redesigns. They do not adjudicate the within-grid estimate and are "
            "not the same estimand as +0.223."
        )

# ---------------------------------------------------------------------------
# Spatial vs longitudinal
# ---------------------------------------------------------------------------
with tabs[4]:
    st.subheader("Spatial versus longitudinal decomposition")
    decomposition = pd.DataFrame(tables_11.get("spatial_longitudinal_decomposition", []))
    naive = pd.DataFrame(tables_11.get("naive_pooled_comparison", []))
    if not decomposition.empty:
        st.dataframe(
            decomposition[
                [
                    "estimand",
                    "analysis_set",
                    "n_events",
                    "n_pairs",
                    "risk_difference",
                    "ci_low",
                    "ci_high",
                    "conditional_logit_or",
                ]
            ].rename(
                columns={
                    "estimand": "Estimand",
                    "analysis_set": "Analysis set",
                    "n_events": "Events",
                    "n_pairs": "Pairs",
                    "risk_difference": "RD",
                    "ci_low": "RD CI low",
                    "ci_high": "RD CI high",
                    "conditional_logit_or": "Conditional OR",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
    if not naive.empty:
        st.markdown("**Naive pooled comparison (unmatched)**")
        st.dataframe(naive, use_container_width=True, hide_index=True)
        st.caption(
            "Naive pooling mixes events across grids and is not a matched or "
            "adjusted comparison. It is shown only as the unadjusted starting point."
        )
    st.markdown(
        """
- **Naive pooled** compares D1 and D0 events across grids; location and event
  composition are not controlled.
- **Between-grid matched** compares different locations in the same basin; the
  contrast is near null or slightly negative.
- **Within-grid matched** compares two events in the same location; the contrast
  is positive but in a selected, unbalanced sample.
- **All-pairs preferred** mixes within- and between-grid pairs and is dominated
  by between-grid pairs, so it is close to the between-grid result.

The spread is a **design/estimand difference**, not evidence of spatial
heterogeneity or a Simpson's-paradox mechanism.
        """
    )

# ---------------------------------------------------------------------------
# Robustness and placebos
# ---------------------------------------------------------------------------
with tabs[5]:
    st.subheader("Robustness, placebos, and leakage checks")
    st.caption(
        "These checks are reported qualitatively. The frontend does not surface "
        "discrimination scores or other deferred diagnostics as validated "
        "headline results; the full numeric tables remain in the v1 documents."
    )

    permutation = pd.DataFrame(tables.get("permutation", []))
    placebos = pd.DataFrame(tables.get("placebos", []))
    next_d = pd.DataFrame(tables.get("next_d_relation", []))
    temporal = pd.DataFrame(tables.get("temporal", []))
    lobo = pd.DataFrame(tables.get("lobo", []))
    phase = pd.DataFrame(tables.get("phase_space", []))
    exposure = pd.DataFrame(tables.get("exposure_sensitivity", []))

    left, right = st.columns(2)
    with left:
        if not permutation.empty:
            row = permutation.iloc[0]
            st.metric("Permutation test p (two-sided)", ui.fmt_num(row.get("perm_p_two_sided"), 2))
            st.caption(
                f"{ui.fmt_int(row.get('permutations'))} within-basin permutations; "
                f"observed percentile {ui.fmt_num(row.get('observed_percentile'), 2)}. "
                "The inherited state does not systematically beat its own permutation."
            )
        if not next_d.empty:
            row = next_d.iloc[0]
            st.metric("Next-event D exact-complement share", ui.fmt_pct(row.get("exact_complement_share"), 1))
            st.caption(
                "Next-event D is mechanically 1 − current NDVI recovery. This is a "
                "leakage positive control, not a placebo and not a discovery."
            )
    with right:
        if not placebos.empty:
            st.markdown("**Placebo and negative-control checks**")
            placebo_view = placebos[
                ["test", "n_total", "n_train", "n_test", "interpretation"]
            ].rename(
                columns={
                    "test": "Check",
                    "n_total": "n total",
                    "n_train": "n train",
                    "n_test": "n test",
                    "interpretation": "Interpretation",
                }
            )
            st.dataframe(placebo_view, use_container_width=True, hide_index=True)

    if not temporal.empty:
        st.markdown("**Temporal holdout: the incremental signal is split-dependent**")
        temporal_view = temporal[
            ["analysis", "outcome", "n_train_period", "n_test_period", "split_role"]
        ].rename(
            columns={
                "analysis": "Split",
                "outcome": "Outcome",
                "n_train_period": "Train events",
                "n_test_period": "Test events",
                "split_role": "Split role",
            }
        )
        st.dataframe(temporal_view.drop_duplicates(), use_container_width=True, hide_index=True)
        st.caption(
            "The primary split is essentially null; the earliest training window "
            "shows a small positive change and the later window does not. This is "
            "not evidence of a stable temporal memory."
        )

    if not lobo.empty:
        st.markdown("**Leave-one-basin-out robustness**")
        lobo_view = lobo[
            ["analysis", "outcome", "n_train", "n_test"]
        ].rename(
            columns={
                "analysis": "Held-out basin",
                "outcome": "Outcome",
                "n_train": "Train events",
                "n_test": "Test events",
            }
        )
        st.dataframe(lobo_view.drop_duplicates(), use_container_width=True, hide_index=True)
        st.caption(
            "The direction of the incremental change is not consistent across "
            "basins. Only some held-out basins exclude a null change. This is a "
            "robustness caveat, not a transfer or ranking claim."
        )

    if not exposure.empty:
        st.markdown("**Exposure-definition sensitivity (crude, descriptive)**")
        pooled_exposure = exposure[exposure["basin"] == "POOLED"].copy()
        if not pooled_exposure.empty:
            pooled_exposure = pooled_exposure[
                [
                    "exposure_definition",
                    "n_valid",
                    "n_D1",
                    "n_D0",
                    "prevalence",
                    "ndvi_risk_difference",
                    "role",
                ]
            ].rename(
                columns={
                    "exposure_definition": "Exposure definition",
                    "n_valid": "n",
                    "n_D1": "D1",
                    "n_D0": "D0",
                    "prevalence": "Prevalence",
                    "ndvi_risk_difference": "Crude NDVI RD",
                    "role": "Role",
                }
            )
            st.dataframe(pooled_exposure, use_container_width=True, hide_index=True)
            st.caption(
                "The choice of exposure changes the sign in some definitions. D "
                "should not be treated as a general 'recovery memory' variable."
            )

    if not phase.empty:
        with st.expander("Phase-space exploration (exploratory, not evidence of hysteresis)"):
            phase_view = phase[
                ["basin", "events_with_trajectory", "events_gap_free_loop", "role"]
            ].rename(
                columns={
                    "basin": "Basin",
                    "events_with_trajectory": "Events with trajectory",
                    "events_gap_free_loop": "Gap-free loops",
                    "role": "Role",
                }
            )
            st.dataframe(phase_view, use_container_width=True, hide_index=True)
            st.caption(
                "The phase-space geometry is exploratory. It is not evidence of "
                "hysteresis, a tipping point, or irreversibility."
            )

# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------
with tabs[6]:
    st.subheader("Read the source documents")
    documents = pd.DataFrame(
        [
            {"stage": "recovery_v1", "key": "methodology", "title": "v1 methodology"},
            {"stage": "recovery_v1", "key": "results", "title": "v1 results"},
            {"stage": "recovery_v1", "key": "limitations", "title": "v1 limitations and assumptions"},
            {"stage": "recovery_v1_1", "key": "methodology", "title": "v1.1 methodology"},
            {"stage": "recovery_v1_1", "key": "results", "title": "v1.1 results"},
            {"stage": "recovery_v1_1", "key": "limitations", "title": "v1.1 limitations and interpretation"},
            {"stage": "recovery_v1_1", "key": "audit", "title": "v1.1 final audit"},
        ]
    )
    choice = st.selectbox(
        "Document",
        range(len(documents)),
        format_func=lambda index: documents.iloc[index]["title"],
    )
    selected = documents.iloc[choice]
    resource = ui.api_get(f"/api/docs/{selected['stage']}/{selected['key']}")
    if ui.is_error(resource):
        ui.show_error(resource)
    else:
        st.markdown(resource.get("markdown", "Document is empty."))

    st.markdown("**Provenance**")
    provenance = v1_1.get("provenance", {})
    st.write(
        {
            "v1.1 source": v1_1.get("source"),
            "v1.1 created_utc": provenance.get("created_utc"),
            "v1.1 role": provenance.get("role"),
            "v1.1 bootstrap": provenance.get("bootstrap"),
        }
    )
    st.caption(
        "The v1.1 package verifies v1 output hashes and reproduces key quantities. "
        "It treats v1's upstream validation as prior evidence and does not "
        "independently revalidate the Layer 0/1 data."
    )

ui.research_footer()
