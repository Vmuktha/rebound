# Data dictionary — Recovery Memory & Twin-Drought feasibility extension

This dictionary documents the immutable inputs inspected for the feasibility
assessment and every derived field/table created under
`results/research_extensions/recovery_memory/`. It is descriptive only. No
field here is imputed, and no value is fabricated.

## 1. Scope, units and conventions

- **Observation period:** 2001-01-01 to 2020-12-01, 240 contiguous calendar
  months for every basin.
- **Basins:** Godavari, Kaveri, Krishna, Narmada, Sabarmati, Mahanadi. The
  Mahanadi run is a **limited-AOI pilot of 1,102 grids**, not full-basin
  coverage. Kaveri is the complete-case set of 3,455 grids after excluding 8
  grids with absent soil moisture; those 8 are not imputed.
- **Grid-event unit:** one row per `(basin, grid_id, event_id)`. A stress event
  is a contiguous episode of `stress_state == 1` with an identified stress end
  and a recovery window.
- **Grid-month unit:** one row per `(basin, grid_id, date)`. The panel is
  complete-case: `observation_available == 1` iff NDVI, LST and soil moisture
  are all present. An absent month has no partially observed indicators.
- **Sign conventions (Layer 1 implementation choice):**
  - NDVI: `lower_is_stress` (only below-envelope values contribute debt).
  - Soil moisture: `lower_is_stress`.
  - LST: `higher_is_stress` (only above-envelope values contribute debt).
  - CSI is the mean of the four aligned stress z-scores (rainfall, NDVI, LST,
    soil moisture); the aligned signs are chosen so that positive = adverse.
- **Missingness:** no imputation at any stage. Missing baseline, missing
  observation and missing recovery components remain missing. A missing month
  breaks continuity and never bridges a stress or recovery window.

## 2. Immutable source inputs

### 2.1 Layer 0 — aligned grid-month stress panel

Paths (selected run per basin):
`results/corrected/phase5-v1/<basin>-layer0[-rerun]/<basin>/layer0_stress_events.csv`
and `layer0_stress.csv`.

| Field | Meaning |
|---|---|
| `basin`, `date`, `lat`, `lon`, `grid_id` | Grid-month identity. `grid_id` is `lat_lon` text and is **not globally unique across basins**; always key by `(basin, grid_id)`. |
| `rainfall`, `ndvi`, `lst`, `soil_moisture` | Raw aligned monthly indicators. CHIRPS rainfall provenance is documented in the Phase 4 ingestion outputs. |
| `complete_case` | Complete-case flag for the four raw indicators. |
| `month` | Calendar month 1–12. |
| `z_rainfall`, `z_ndvi`, `z_lst`, `z_soil_moisture` | Standardized anomalies. |
| `z_*_aligned` | Direction-aligned anomalies; positive = adverse. Rainfall, NDVI and soil moisture are negated; LST is not. |
| `CSI` | Composite Stress Index = mean of the four aligned anomalies. |
| `stress_state` | 1 in a stress month, 0 otherwise. |
| `stress_start`, `stress_end` | Event boundary flags. |
| `recovery_window` | 1 inside the post-stress recovery window. |
| `months_since_stress_end` | Months elapsed since the stress end (0 at the end month). |

The Layer 0 CSI during stress is used in this feasibility work only as the
current-event severity measure `max_csi_stress`. It is not an outcome and is
not derived from the recovery outcome.

### 2.2 Layer 1 v2 — recovery engine

Paths: `results/corrected/layer1-v2-final/<basin>/grid_month_recovery.csv`,
`recovery_event_summary.csv`, `basin_monthly_srri.csv`,
`indicator_diagnostics.csv`, `rrm_baselines.csv`, `run_manifest.json`,
`SCIENTIFIC_CHOICES.md`.

#### Grid-month recovery fields (`grid_month_recovery.csv`)

| Field pattern | Meaning |
|---|---|
| `ndvi`, `lst`, `soil_moisture` | Raw observed indicators (complete-case rows). |
| `stress_state`, `stress_start`, `stress_end`, `recovery_window` | Event/phase flags inherited from Layer 0 processing. |
| `observation_available` | 1 iff all three indicators are observed. |
| `event_id` | Contiguous event identifier within grid; `0` outside events. |
| `months_since_stress_end` | Months since stress end. |
| `first_post_window_assessment` | 1 at the first observed non-stress month after the full window. |
| `recovery_phase_failure` | Internal phase flag used by failure detection. |
| `rrm_available_<ind>` | 1 if the calendar-month RRM baseline exists. |
| `rrm_median_<ind>`, `rrm_iqr_<ind>`, `rrm_low_<ind>`, `rrm_high_<ind>` | Per-calendar-month baseline centre and envelope. `gamma = 0.75`, minimum 8 stable samples, width floor 0.05. |
| `in_envelope_<ind>` | 1 if the observed value lies inside the RRM envelope. |
| `delta_<ind>` | Instantaneous one-sided adverse debt; 0 inside the envelope or on the favourable side; positive adverse. Masked outside recovery windows. |
| `rdi_<ind>` | **Cumulative** recovery debt index within the event-local recovery window. Masked outside windows; missing baseline propagates NaN. |
| `stable_run_<ind>` | Consecutive in-envelope observed months within the event. |
| `recovery_achieved_<ind>` | 1 once `stable_run >= 2` inside the window and `months_since_stress_end <= 6`. |
| `delayed_recovery_failure_<ind>` | Event-level non-recovery beyond `tau_r = 6`; in this dataset it coincides with `recovery_achieved == 0` at the event level. |
| `false_recovery_<ind>` | Recovered then exited the envelope within the 3-month lookahead. |
| `persistent_degradation_<ind>` | Sustained 4-month adverse slope beyond the indicator-specific threshold magnitude 0.01. |
| `recovery_failure_<ind>` | Composite = delayed OR false OR persistent. **Near-saturated; see report.** |
| `false_recovery_assessable_<ind>`, `persistent_degradation_assessable_<ind>` | Nullable assessability flags. |
| `srri` | Unweighted mean of `rdi_ndvi`, `rdi_lst`, `rdi_sm`; NaN if any component is missing; only defined inside recovery windows. |
| `srri_components_available` | Number of available RDI components. |

In the raw Layer 1 file the soil-moisture columns are named
`rdi_soil_moisture` and `recovery_failure_soil_moisture`. Stage 3 and this
feasibility work use the aliases `rdi_sm` and `*_sm` where a short suffix is
convenient.

#### Event-summary fields (`recovery_event_summary.csv`)

Long format: one row per `(basin, grid_id, event_id, indicator)`, exactly three
indicator rows per event. Identical event-boundary fields across the three
rows.

| Field | Meaning |
|---|---|
| `stress_start_date`, `stress_end_date` | Event boundaries. |
| `recovery_window_start`, `recovery_window_end` | Six-month (or shorter) recovery window. |
| `recovery_window_months` | Number of window months (0–6). |
| `recovery_achieved` | Event-level max of the monthly achieved flag. |
| `delayed_recovery_failure`, `false_recovery`, `persistent_degradation`, `recovery_failure` | Event-level max of the corresponding monthly flags. |
| `max_rdi` | Maximum **cumulative** RDI in the event window. |
| `event_status` | `assessable`, `no_stress_end`, `no_recovery_window`, `incomplete_recovery_window`, `insufficient_post_window_followup`. |
| `event_assessable` | 1 only when the event has a stress end, a full 6-month window and at least one observed post-window non-stress month. |
| `has_stress_end`, `has_recovery_window`, `recovery_window_complete`, `has_post_window_followup` | Components of assessability. |
| `*_assessable` | Nullable per-failure-type assessability. |
| `*_assessed` | Nullable per-failure-type outcome (0/1 where assessable, NaN otherwise). |

#### Other Layer 1 outputs

- `basin_monthly_srri.csv`: monthly basin aggregates. `srri_mean_in_window`
  is the primary descriptive aggregate; `srri_mean_all` is descriptive only.
- `indicator_diagnostics.csv`: per-basin/indicator event and outcome counts.
- `rrm_baselines.csv`: calendar-month RRM baselines per grid/indicator.

### 2.3 Stage 3 — grid fragility features

Path: `results/corrected/stage3-v2-final/stage3_grid_features.csv`.

| Field | Meaning / caveat |
|---|---|
| `coverage`, `coverage_note` | Available-data vs limited-AOI pilot. |
| `rdi_ndvi`, `rdi_lst`, `rdi_sm`, `srri` | Grid-level aggregates of Layer 1 debt. |
| `failure_frequency`, `stress_frequency`, `true_recovery_duration` | Grid-level outcome summaries. **Outcome-derived.** |
| `*_pct` | Within-basin percentile versions. |
| `extreme_fragility`, `fragility_threshold_srri_pct` | Top-5% SRRI tail flag. |
| `cluster` | Silhouette-selected KMeans fragility regime. |
| `lambda_r`, `afri`, `curvature_strength`, `interaction_strength` | AFRI = `lambda_r * curvature * mean(RDI percentiles)`. **Outcome-derived and partly circular; not a clean pre-event covariate.** |

**Feasibility consequence:** Stage 3 grid features may be used as descriptive
strata or sensitivity covariates, but not as primary controls in a model that
claims to avoid outcome-derived leakage. Pre-event controls must be
constructed from information strictly before the current event.

### 2.4 Stage 4 coverage

Path: `results/corrected/stage4-v2-final/missingness_coverage.csv`.

Used only for observed grid-month totals and observed fractions. It reports
coverage as `available-data` for five basins and `limited-AOI pilot` for
Mahanadi. No Stage 4 model output is used as an input to the feasibility
decision.

## 3. Derived feasibility fields

Created in `feasibility_diagnostics/compute_feasibility.py` from immutable
inputs. None of these are written back to the corrected outputs.

| Field | Definition |
|---|---|
| `prev_event_id` | Immediately preceding event in the same `(basin, grid_id)` by `event_id`. |
| `prev_*` | Previous-event versions of event boundaries, outcomes and recovery times. |
| `prior_known_pre` | 1 iff the immediately preceding event is `event_assessable == 1` **and** its `recovery_window_end` is strictly before the current `stress_start_date`. This guarantees the inherited state is known before the current event begins. |
| `prior_deficit` | Primary binary inherited-state exposure: `1 - prev_recovery_achieved_ndvi` among events with a known prior state. 1 = prior NDVI event did not achieve stable recovery; 0 = prior NDVI event recovered. |
| `eligible` | `prior_known_pre == 1` and current `event_assessable == 1`. This is the Experiment A/C analysis set. |
| `D1`, `D0` | Eligible events with `prior_deficit == 1` / `== 0`. |
| `prev_max_srri` | Prior event maximum cumulative SRRI (continuous inherited-state exposure). |
| `prev_mean_srri` | Prior event mean SRRI. |
| `rec_time_ndvi`, `rec_time_lst`, `rec_time_sm` | First `months_since_stress_end` at which the indicator's `recovery_achieved == 1` inside the recovery window. Only defined for recovered events; observed range 2–6 months. |
| `rec_time_gap` | `max(rec_time_ndvi, rec_time_lst, rec_time_sm) - min(...)` only where all three are valid. |
| `all3_rec_time` | 1 iff all three recovery times are valid. |
| `all3_recovered` | 1 iff all three indicators achieved recovery. |
| `any_recovered` | 1 iff at least one indicator achieved recovery. |
| `max_csi_stress` | Maximum Layer 0 CSI over the event's stress months; current-event severity `S`. |
| `max_srri`, `mean_srri` | Current-event maximum/mean SRRI inside the recovery window; recovery-debt outcomes. |
| `pre12_obs` | Number of observed months in the 12 months before the current stress start (0–12). |
| `post6_obs` | Number of observed months in the 6 months after the current recovery-window end (0–6). |
| `n_triple_window` | Observed months inside the current recovery window (complete-case triple). |
| `S_z` | `max_csi_stress` standardized within basin; used only for caliper arithmetic. |
| `year`, `month_start` | Current event start year and calendar month. |
| `prev_ndvi_slow`, `prev_all3_recovered`, `prev_none_recovered` | Alternative prior-state exposure definitions used in sensitivity. |

## 4. Feasibility diagnostic tables

All tables are written under
`results/research_extensions/recovery_memory/feasibility_diagnostics/`.
Rows labelled `POOLED` aggregate all six basins; they are not a seventh basin.

| File | Contents |
|---|---|
| `sample_size_waterfall.csv` | Per-basin and pooled event counts, assessability, prior-state availability, D prevalence, censoring reasons. |
| `event_status_censoring.csv` | Event-status counts among all events and among prior-known events, with percentages. |
| `indicator_outcomes.csv` | Per-basin/indicator recovered, not recovered, recovery-time availability, persistent degradation, false recovery, delayed recovery, composite failure, RDI summaries. |
| `experiment_a_matching_support.csv` | Within-grid blocks, within-grid D1 with severity caliper, between-grid caliper support, exact-cell support, outcome availability. |
| `balance_smd.csv` | Pre-match standardized mean differences for D1 vs D0 on severity, duration, gap, location, pre-event coverage and (flagged) outcome-derived grid aggregates. |
| `experiment_b_recovery_gap.csv` | All-three recovery-time counts, gap mean/median/SD/range, gap histogram, phase-space candidate counts, SRRI availability. |
| `recovery_time_gap_distribution.csv` | Gap value counts and percentages per basin/pooled. |
| `indicator_discordance.csv` | Eight multi-indicator recovery patterns (all, none, single-indicator, two-indicator). |
| `experiment_c_support.csv` | S distributions by D, overlap coefficient, S-quintile support, complete-case counts, grid-covariate availability. |
| `continuous_exposure_support.csv` | Distribution of prior `max_srri` and its separation by binary D. |
| `exposure_definition_sensitivity.csv` | Alternative prior-state definitions with prevalence and crude NDVI non-recovery contrasts. |
| `severity_support_grid.csv` | S quintile × D counts per basin. |
| `experiment_d_validation_design.csv` | Temporal holdout at 2012, leave-one-basin-out sizes, future-placebo availability, year span. |
| `temporal_counts.csv` | Per-basin/year eligible and D1 counts. |
| `data_integrity_checks.csv` | 17 data-integrity checks with value, expectation, status and note. |
| `descriptive_outcomes_by_D.csv` | Crude descriptive non-recovery rates by D for NDVI/LST/SM. **Not inferential.** |
| `detectability_mdd.csv` | Simple two-proportion minimum detectable difference arithmetic. **Design diagnostic only.** |
| `key_numbers.json` | Machine-readable headline counts and software versions. |
| `compute_feasibility.py` | Reprogrammable script that regenerates every table in this directory from the immutable inputs. |

### 4.1 Top-level `sample_size_and_coverage.csv`

One row per basin plus `POOLED`. Columns:

`coverage_scope`, `grids_stage3`, `grids_with_events`, `total_grid_months`,
`observed_grid_months`, `observed_fraction`, `grid_events`,
`assessable_events`, `assessable_share`, `prior_known_pre`,
`eligible_current_assessable`, `eligible_share_of_prior_known`,
`inherited_deficit_D1`, `inherited_no_deficit_D0`, `D_prevalence`,
`D_continuous_prior_max_srri_available`, `all3_recovery_time`,
`all3_recovery_time_share`, `phase_space_candidates`,
`time_outcome_available_ndvi`, `time_outcome_censored_ndvi`,
`within_grid_both_levels`, `within_grid_D1_within_caliper`,
`between_grid_D1_with_caliper_candidate`, `exact_cell_D1_with_support`,
`S_overlap_coefficient`, `gap_median`, `gap_mean`.

## 5. Censoring, event status and missingness conventions

- `assessable` = stress end + full 6-month window + at least one observed
  post-window non-stress month. Only assessable events contribute to the
  primary complete-case recovery outcome.
- `incomplete_recovery_window` = fewer than 6 window months (right-censored
  early).
- `no_stress_end` = the episode has not ended in the record (right-censored).
- `no_recovery_window` = no window was formed.
- `insufficient_post_window_followup` = full window but no observed
  post-window month.
- Non-recovered assessable events are **not** missing: they are observed
  failures for the binary completion outcome and administratively censored at
  6 months for time-to-recovery. They must not be treated as missing or as
  events beyond 6 months.
- `recovery_failure` is a composite of delayed, false and persistent flags. It
  is **near-saturated** (96.6–98.8% among eligible events) and is not a good
  primary binary outcome. Use `recovery_achieved`, `rec_time_*`, `max_srri` and
  the individual failure types instead.
- `srri` is missing when any RDI component is missing. In-window availability
  is 99.76%; the remaining 0.24% is missing baseline/observation, not zero.

## 6. Known caveats attached to the inputs

1. **Mahanadi is a limited-AOI pilot** (1,102 grids), not a full basin.
2. **Kaveri excludes 8 soil-moisture-incomplete grids**; no imputation.
3. **CHIRPS rainfall** is used to compute Layer 0 CSI. Historical
   `data/imd_rainfall/*.nc` and `data/external/spi_basin_monthly_clean.csv`
   are absent in this snapshot; the Stage 4 SPI uses the canonical CHIRPS
   grids. The rainfall/SPI provenance must be carried into any downstream
   report.
4. **RDI is an implementation choice**, not a manuscript equation. The
   one-sided direction map and the `rdi_epsilon = 0.05` / saturation 100 caps
   are documented in the Layer 1 `SCIENTIFIC_CHOICES.md`.
5. **`grid_id` is not globally unique across basins.** Always key by
   `(basin, grid_id)`; several coordinate strings occur in more than one basin.
6. **Stage 3 AFRI and related features are outcome-derived.** They are not
   clean pre-event controls and must not be used to claim leakage-free
   validation.
7. **No exogenous environmental covariate table** (aridity, elevation, land
   cover, irrigation) is present in the corrected outputs. Between-grid
   matching can use location and pre-event history, not unmeasured
   environmental similarity.
