# Methodology — Recovery Memory & Twin-Drought implementation v1

This document records the implemented design. The authoritative specification is
`../analysis_specification.md`; this file does not re-open design choices. Where
the implementation had to resolve an ambiguity, the deviation is stated here,
in `analysis_manifest.json`, and in `final_audit.md`.

## 1. Scope and provenance

- Observation period: 2001-01 to 2020-12 (240 months), complete-case grid-month
  panel.
- Basins: Godavari, Kaveri, Krishna, Narmada, Sabarmati, Mahanadi.
- Mahanadi is a **1,102-grid limited-AOI pilot**, not full-basin coverage.
- Kaveri excludes 8 soil-moisture-incomplete grids. Missing values are retained
  as missing; there is no imputation anywhere.
- Inputs are the immutable corrected Layer 0/1 outputs and
  `stage3_grid_features.csv` (only `lat`/`lon` are used, as structural
  coordinates). Stage 3 `afri`, `lambda_r`, `srri`, and `failure_frequency` are
  outcome-derived and are **not** used as predictors.
- Identifier convention: `grid_key = basin|grid_id` and
  `event_key = grid_key|event_id`. `grid_id` alone is not globally unique.

## 2. Events, assessability, and the inherited state

An event is a contiguous stress episode with a stress end and a recovery
window. An event is **assessable** when the stress end, the full six-month
recovery window, and at least one observed post-window month exist. A missing
month breaks continuity; it never bridges a window.

For event *t* in a grid, let *t−1* be the immediately preceding event. The
inherited state is **known** only when *t−1* is assessable and its
recovery-window end is strictly before the current stress start. Otherwise the
state is `unknown` and is retained, never forced into D=0 or D=1.

```
D = 1   if the preceding event did not achieve NDVI recovery at the event level
D = 0   if the preceding event achieved NDVI recovery
D = NaN if the inherited state is unknown
eligible = assessable(current) AND prior state known
```

Primary outcome: NDVI recovery completion within the six-month window.
Recovery **time** is the first month with `recovery_achieved == 1`, an integer
2–6. An assessable event that never recovers is **administratively censored at
month 6**; censoring is not failure and is not silently recoded as a late
recovery. Secondary outcomes are LST completion, soil-moisture completion,
`max_srri`, and the three `persistent_degradation_*` flags. The composite
`recovery_failure` is near-saturated and is excluded from primary analysis.

Current-event severity `S_z` is the basin-standardised maximum CSI during the
current stress months. It is measured before the recovery window and is not
outcome-derived. `prior_max_srri` is a secondary exposure measured in the
preceding event's recovery window, before the current start.

## 3. Sample and reconciliation

The pipeline reconstructs 102,294 grid events. Eligibility yields 13,123 events
(2,103 D1, 11,020 D0). Seven feasibility quantities are recomputed and compared
before any modelling; the pipeline aborts if any differ. All seven match
exactly: 13,123 eligible; 2,103 D1; 11,020 D0; 7,137 all-three recovery times;
102,294 grid events; 37,963 assessable; 29,096 prior-known.

## 4. Experiment A — matched twin droughts

### 4.1 Matching

Caliper: absolute difference in `S_z` ≤ **0.25** (within-basin severity SD).
The caliper is applied to `S_z`, so it is already in SD units.

- **A1 within-grid:** inside each exact grid block, an optimal 1:1 assignment
  (`scipy.optimize.linear_sum_assignment`) maximises cardinality and then
  minimises total |ΔS|. The same physical grid supplies both events, which
  controls all time-invariant grid confounders. No event is used twice and the
  same event cannot be both sides of a pair.
- **A2 between-grid:** exact strata are `basin × S-quintile × latitude-quintile
  × longitude-quintile`. Inside each stratum the same optimal 1:1 assignment is
  used, with the caliper and a same-grid exclusion. Primary matching is 1:1
  **without replacement**. The 3:1 with-replacement and 0.50 SD caliper runs are
  sensitivities, not substitutes for the primary design.
- **Preferred all-pairs set:** one pair per exposed event, using the within-grid
  pair when available and otherwise the between-grid pair.

Every matched pair carries real `event_key`, `grid_key`, `grid_id`, event IDs,
start dates, severity values, and both outcomes. Repeated events in one grid are
counted as repeated events, not as independent grids.

### 4.2 Estimation

For binary outcomes the estimand is the paired risk difference
`mean(Y_exposed − Y_control)`; for continuous debt it is the paired mean
difference. Confidence intervals are **exposed-grid cluster percentile
bootstraps** (2,000 draws, seed 20261210; 1,000 for large sensitivity sets).
This respects repeated events within a grid.

Time-to-recovery uses a discrete-time logit at months 2–6 with month dummies and
cluster-robust standard errors by matched pair. Exposed/control indicators are
included; the reported quantity is the D odds ratio. Non-recovery is censored at
month 6, not treated as an event. Kaplan–Meier curves count non-recovered events
as censored at month 6, so the month-6 cumulative recovery equals the observed
completion proportion; this is checked in the tests.

Balance is reported as standardised mean differences before and after matching,
with a target of |SMD| < 0.10. The pipeline reports the target as a diagnostic;
it does **not** silently drop covariates or re-match until balance is achieved.

## 5. Experiment B — decoupling of recovery times

The analysis set is the 7,137 eligible events where all three recovery times
are genuinely observed (all-three completion). This is a selected set and is
labelled as such. The gap is `max(time_NDVI, time_LST, time_SM) − min(...)` in
whole months, with support 0–4.

- Distribution by basin and pooled, with mean, median, and SD.
- Pre-specified high-gap summary: P(gap ≥ 2) by D, with grid-cluster bootstrap.
- OLS sensitivity for the mean gap on D, S, and D×S with basin fixed effects in
  the pooled model and cluster-robust inference by grid.
- Ordinal logit for gap 0–4 on D, S, D×S with basin fixed effects; cluster
  bootstrap CI (200 draws because the ordered model is expensive).
- Eight mutually exclusive recovery patterns (all recovered; none; each single
  indicator; each pair). Pattern distribution by D and a multinomial logit
  relative to all-recovered, with cluster-bootstrap odds-ratio intervals.
- Indicator-specific recovery-time summaries.

The ordinal and multinomial models are associational. They describe which
indicator combinations move together; they do not identify a causal mechanism.

## 6. Experiment C — compound recovery memory

The complete-case analysis frame is 13,123 events for the D/S/outcome model and
12,981 for the full control model. Controls are measured before the current
event: stress duration, gap since the prior window, 12-month observation
coverage, pre-event aligned NDVI/LST/SM means, start month, and year. Basin fixed
effects are included in the pooled model; inference is cluster-robust by grid.

Models:

- binary completion for NDVI, LST, SM using a linear-probability model (the
  coefficient is a risk difference);
- continuous `max_srri` using OLS;
- pooled and per-basin estimates;
- a natural-spline sensitivity in S with additive D;
- common-support diagnostics: overlap coefficient of the S distribution,
  S-quintiles containing both D levels, and complete-case counts;
- a descriptive S × D prediction surface, with cells marked supported only when
  both D levels have observations in that S neighbourhood.

The S × D interaction is **exploratory**, as fixed by the feasibility package.
No causal interaction or threshold claim is made.

## 7. Experiment D — validation and leakage

Models are deliberately simple and pre-specified:

- **Baseline:** `S_z` + pre-event controls + month dummies + basin dummies.
- **Extended:** baseline + D.
- **Continuous:** the same structure for `max_srri`, evaluated by RMSE/MAE.

Evaluation:

- **Temporal holdout:** primary train ≤ 2012 / test > 2012. The two
  pre-specified sensitivity splits, ≤ 2010 and ≤ 2014, are also run and labelled
  as sensitivities. No model is selected on the test set.
- **Leave-one-basin-out (LOBO):** train on five basins, test on the sixth,
  repeat six times; report per-basin and pooled out-of-fold metrics. Mahanadi is
  flagged as a pilot.
- **Permutation negative control:** permute D within basin in the training set,
  refit 200 times, and compare the observed incremental AUC with the null
  distribution.
- **Future-state placebo:** add the next event's severity (`next_S_z`) to the
  baseline. This is measured after the current event but is not constructed from
  the current outcome, so it is a valid temporal placebo.
- **Next-D leakage positive control:** the feasibility text proposed the next
  event's inherited state. In this data `next_D = 1 − current NDVI recovery`
  exactly (4,252/4,252 cases), so it is structurally the outcome. It is retained
  only as a positive control demonstrating the leakage channel, never as a
  placebo.
- **Historical comparison:** the state two events back (`D_prev2`) should be
  weaker than the immediately preceding state.
- **Leakage audit:** every predictor's source and availability are tabulated;
  outcome/window features and Stage 3 outcome-derived aggregates are excluded.

## 8. Exploratory phase space

For each all-three event, real monthly observations from 12 months before the
stress start through 6 months after the window end are standardised and
projected into NDVI–LST–SM space. The implementation reports pre/post centroids,
return distance, loop area, orientation, and lagged correlations. These are
descriptive geometry. The design cannot identify hysteresis, tipping points, or
irreversibility, and no such claim is made.

## 9. Estimator substitutions

`statsmodels` and `lifelines` are not installed in the project environment.
The following are implemented directly in `stats.py` using NumPy/SciPy:

- cluster-robust OLS by sandwich estimator;
- cluster-robust logistic regression by maximum likelihood with a sandwich
  covariance;
- ordered logit by direct likelihood maximisation;
- discrete-time survival logit;
- percentile bootstrap intervals;
- AUC, Brier score, RMSE, MAE, calibration slope/intercept.

The substitutions change the software, not the pre-specified estimand. They are
also recorded in `analysis_manifest.json`.

## 10. Determinism and reproducibility

Seed 20261210; NumPy `default_rng`; fixed bootstrap and permutation counts;
sorted strata and event keys; no random train/test selection. The pipeline
writes every table it reports and both manifests. Re-running from the same
immutable inputs reproduces the same counts and estimates; the only expected
difference is the manifest timestamp and runtime.

## 11. Deviations and reconciliations

1. **Within-grid 376 vs actual pairs.** The feasibility's 376 counts every D1
   event in a grid once the first D1 in that grid has a caliper candidate. The
   implementation matches individual events: 370 D1 events are individually
   eligible and 363 pairs are formed (358 unique exposed grids). Both numbers are
   reported; the 376 is not used as a pair count.
2. **Placebo.** As described in §7, the next-D placebo is unusable because it is
   mechanically the outcome. Future severity is reported as the valid placebo
   and next-D as a leakage positive control.
3. **Temporal sensitivity splits.** The primary split is ≤2012; the ≤2010 and
   ≤2014 splits are included because the feasibility specification lists them.
   Counts reproduce exactly: 5,672/7,451 and 8,168/4,955.
4. **Optional temporal placebo.** Randomly shifting event dates was optional in
   the specification and is not implemented; it was not needed to interpret the
   validation, and a date-shift placebo would break the event-window structure.
