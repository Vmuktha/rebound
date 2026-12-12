# Data dictionary — implementation v1

This dictionary describes the files created under
`results/research_extensions/recovery_memory/implementation_v1/`. It complements
the feasibility dictionary (`../data_dictionary.md`), which documents the
immutable Layer 0/1 inputs. Nothing here is imputed.

## 1. Conventions

- `basin` is the canonical six-basin name. Mahanadi is a limited-AOI pilot.
- `grid_key = basin|grid_id`; `event_key = grid_key|event_id`.
- Dates are ISO `YYYY-MM-DD`, month starts.
- `D ∈ {0,1}` is the primary exposure: 1 = preceding event did not achieve NDVI
  recovery; 0 = it did; missing when the prior state is unknown.
- Recovery times are integers 2–6. A non-recovered assessable event is censored
  at month 6 and has no recovery time.
- `S_z` is current-event severity standardised within basin. `max_srri`, NDVI,
  LST, and SM recovery flags are outcomes, never predictors.
- `observed = 1` means NDVI, LST, and soil moisture are all present in that
  grid-month. No partial observation is treated as observed.

## 2. Datasets (`datasets/`)

### `event_history.parquet` — 102,294 rows

One row per grid event (all events, not only eligible).

| Field | Meaning |
|---|---|
| `basin`, `grid_id`, `grid_key`, `event_id`, `event_key` | Event identity. |
| `stress_start_date`, `stress_end_date` | Stress episode boundaries. |
| `recovery_window_start`, `recovery_window_end`, `recovery_window_months` | Six-month post-stress window. |
| `event_status`, `event_assessable` | Window completeness and assessability. |
| `prior_known_pre` | 1 iff the prior event is assessable and its window ends before the current start. |
| `inherited_state` | `recovered`, `unresolved`, or `unknown`. |
| `D` | Primary exposure; NaN when `unknown`. |
| `eligible` | 1 iff current assessable and prior state known. |
| `prev_event_id`, `prev_event_key`, `prev_event_assessable`, `prev_recovery_achieved_ndvi`, `prev_recovery_window_end`, `prev_max_srri` | Immediately preceding event fields, for audit. |
| `prior_max_srri` | Secondary exposure: max SRRI in the preceding recovery window. |
| `gap_months` | Months from prior window end to current stress start. |
| `S_z`, `max_csi_stress`, `stress_duration_months` | Current-event severity and duration. |
| `pre12_obs`, `post6_obs` | Observed months in the 12-month pre window and 6-month post window. |
| `year`, `month_start`, `lat`, `lon` | Event timing and structural location. |
| `rec_time_ndvi/lst/sm`, `rec_time_gap` | Observed recovery times; gap = max − min. |
| `all3_rec_time`, `all3_recovered`, `any_recovered` | Multi-indicator completion summaries. |
| `recovery_achieved_ndvi/lst/sm` | Binary event-level completion. |
| `persistent_degradation_ndvi/lst/sm` | Sustained adverse slope flags, masked where not assessable. |
| `false_recovery_ndvi/lst/sm` | Recovered then left the envelope, masked where not assessable. |
| `max_srri`, `mean_srri`, `max_rdi_ndvi/lst/sm` | Outcome-side recovery debt. |
| `pre_ndvi_aligned`, `pre_lst_aligned`, `pre_sm_aligned` | 12-month pre-event aligned anomalies (≥ 6 observed months). |

### `inherited_state.parquet` — 13,123 rows

The eligible analysis set, with event and outcome fields plus matching strata:

| Field | Meaning |
|---|---|
| `stratum` | Exact `basin|S_quintile|lat_quintile|lon_quintile` block. |
| `S_z_q`, `lat_q`, `lon_q` | Within-basin quintile labels used to build the stratum. |

### `recovery_outcomes.parquet` — 13,123 rows

Compact outcome and predictor table for Experiments B/C/D: identity, D, S_z,
controls, all binary/continuous outcomes, and censored recovery times.

### `trajectories.parquet` — 415,089 rows

One row per eligible-event grid-month in the 12-month pre through 6-month
post-window span. A grid-month can appear under more than one overlapping event;
this is real overlap, not duplication of a fabricated observation.

| Field | Meaning |
|---|---|
| `date`, `rel_month` | Calendar month and months relative to stress start (negative = pre). |
| `phase` | `pre`, `stress`, `recovery_window`, or `post`. |
| `observed` | 1 iff all three indicators are observed. |
| `ndvi`, `lst`, `soil_moisture`, `rainfall` | Observed values; NaN stays NaN. |
| `rrm_median_*`, `rrm_low_*`, `rrm_high_*` | Reference-model median and envelope (derived). |
| `rdi_*`, `srri` | Debt indices (derived outcome-side quantities). |
| `recovery_achieved_*` | Point-in-window completion flags. |
| `event_key`, `grid_key`, `event_id`, `is_eligible` | Identity. |
| `stress_start_date`, `stress_end_date`, `recovery_window_end`, `stress_duration_months` | Event geometry. |

### `matched_pairs.parquet` — 12,505 rows

All matched sets stacked: `A_all_primary` (2,037), `A1_within_primary` (363),
`A2_between_primary` (2,031), `A2_sens_caliper_0.50` (2,059), and
`A2_sens_1to3_replacement` (6,015). Each row is one real pair.

| Field | Meaning |
|---|---|
| `pair_id`, `set`, `match_type`, `is_self_match` | Pair identity and design. |
| `exposed_*`, `control_*` | Event/grid IDs, start dates, severity, D. |
| `abs_delta_S_z` | Absolute severity difference; ≤ caliper. |
| `exposed_/control_recovery_achieved_*` | Paired outcomes. |
| `exposed_/control_rec_time_*` | Observed times (NaN if censored). |
| `exposed_/control_time_censored_*` | 1 for non-recovered, 0 for recovered, NaN if outcome missing. |

### `phase_space.parquet` and `phase_space.csv` — 7,137 rows

One row per all-three-completion event: trajectory counts, pre/post centroids,
centroid shifts, return distance (z and normalised), loop area and orientation
(pairwise and 2-D projections), lagged correlations, and the event's D and
outcomes. `analysis_role` is exploratory.

## 3. Tables (`tables/`)

### Sample and reconciliation

| File | Contents |
|---|---|
| `sample_flow.csv` | Basin-level grids, events, assessable, prior-known, eligible, D1/D0, unknown, all-three, NDVI recovered/censored, coverage note. |
| `feasibility_reconciliation.csv` | Seven feasibility quantities, reproduced value, feasibility value, match flag. |
| `experiment_a_matching_counts.csv` | Eligible, D1/D0, grids, within pairs/events/grids, 370 individually eligible D1, 376 feasibility upper bound, between pairs/events/grids, unmatched reasons, caliper. |
| `experiment_a_exposure_sensitivity.csv` | Six alternative exposure definitions with prevalence and crude NDVI risk difference (descriptive only). |
| `basin_atlas.csv` | Per-basin summary: coverage, grids, events, eligible, history states, pair counts, D1/D0 completion, SRRI, all-three, phase-space counts, C interaction, LOBO AUC. |

### Experiment A

| File | Contents |
|---|---|
| `experiment_a_effects.csv` | One row per set × basin × outcome: n pairs, exposed/control means, paired effect, bootstrap CI, p-value, risk ratio, method, censoring counts, convergence. |
| `experiment_a_balance.csv` | SMD before/after for eight covariates, by set and basin, with target flag. |
| `experiment_a_km.csv` | Kaplan–Meier-style monthly at-risk/events/censored/cumulative recovery by set, basin, group. |

### Experiment B

| File | Contents |
|---|---|
| `experiment_b_gap_distribution.csv` | Gap 0–4 counts, percentages, mean/median/SD by basin and pooled. |
| `experiment_b_gap_high_probability.csv` | P(gap ≥ 2) by D, risk difference, cluster-bootstrap CI. |
| `experiment_b_gap_models.csv` | OLS gap model terms (D, S, D×S), cluster-robust SE/CI, R². |
| `experiment_b_ordered_logit.csv` | Pooled ordinal-logit D term, log-odds, OR, bootstrap CI, convergence. |
| `experiment_b_indicator_times.csv` | Indicator-specific recovery-time summaries. |
| `experiment_b_patterns.csv` | Eight recovery patterns by basin and D. |
| `experiment_b_multinomial.csv` | Pattern-vs-all-recovered multinomial D log-odds/OR and bootstrap CI. |

### Experiment C

| File | Contents |
|---|---|
| `experiment_c_support.csv` | n, D1/D0, S means/SDs, overlap coefficient, quintile support, complete-case counts. |
| `experiment_c_models.csv` | Outcome × basin × term estimates, SE, CI, n, clusters, R², role. |
| `experiment_c_spline.csv` | Additive natural-spline sensitivity; D is interpretable, spline terms are not individually interpreted. |
| `experiment_c_surface.csv` | Descriptive S × D prediction grid with fixed controls, observation counts, support flag. |

### Experiment D

| File | Contents |
|---|---|
| `experiment_d_temporal.csv` | Primary and sensitivity temporal splits: n, baseline/extended metric, delta, bootstrap CI, calibration, RMSE/MAE. |
| `experiment_d_lobo.csv` | Six leave-one-basin-out folds × four outcomes. |
| `experiment_d_oof.csv` | Pooled out-of-fold NDVI metrics. |
| `experiment_d_permutation.csv` | Observed delta AUC, permutation mean/SD, two-sided p, percentile. |
| `experiment_d_permutation_distribution.csv` | The 200 permutation deltas. |
| `experiment_d_placebos.csv` | Future-severity placebo, next-D leakage positive control, prior2 historical comparison. |
| `experiment_d_next_d_relation.csv` | Exact complement check: 4,252/4,252, zero mismatches. |
| `leakage_audit.csv` | Feature, source, availability, and role for every predictor class. |

### Exploratory

| File | Contents |
|---|---|
| `phase_space_aggregate.csv` | Per-basin and pooled return distance, loop area, orientation, correlations; role = exploratory. |

## 4. Models (`models/`)

| File | Contents |
|---|---|
| `summary.json` | Event/eligible/D1/D0/all-three counts, pair counts, unique exposed units, temporal and phase-space counts, runtime, software versions. |
| `config.json` | Seed, caliper, ratio, sensitivities, bootstrap/permutation counts, split year, tau, minimum pre/post months, outcome hierarchy, basins, coverage, no-imputation and exclusion flags. |

## 5. Figures (`figures/`)

| File | Contents |
|---|---|
| `fig1_twin_event.png` + `fig1_pair_used.csv` | A real within-grid pair; the companion CSV records the exact pair, event IDs, grid IDs, dates, D, severity, and outcomes. |
| `fig2_within_grid.png` | Within-grid paired completion and effects. |
| `fig3_recovery_times.png` | Indicator-specific recovery-time distributions. |
| `fig4_decoupling.png` | Gap distribution and pattern shares. |
| `fig5_phase_space.png` | Exploratory phase-space geometry. |
| `fig6_compound_surface.png` | Descriptive S × D surface with unsupported cells marked. |
| `fig7_cross_basin.png` | Cross-basin forest of matched effects. |
| `fig8_inherited_state.png` | Inherited-state composition by basin. |

Every plotted point is traceable to a real event/grid via the dataset or the
companion CSV. Derived, estimated, and exploratory content is labelled in the
figure or its source table; no point is a synthetic observation.

## 6. Dashboard (`dashboard/`)

`pairs.parquet` contains the primary matched sets and the compact columns used by
`GET /api/recovery-memory/pairs` and the Twin Event Inspector. Pair detail adds
the real monthly trajectory for both events and an explicit provenance map:
observed grid-month values, derived geometry/RRM bands, estimated pair-level
effects (reported only in aggregate tables), and exploratory phase-space content.
