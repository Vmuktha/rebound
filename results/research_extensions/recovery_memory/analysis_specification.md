# Analysis specification — Recovery Memory & Twin-Drought

**Status:** Prompt 1 feasibility specification. Nothing in this document has
been estimated in Prompt 1. It defines the designs that Prompt 2 may implement
if approved, with pre-specified exposures, outcomes, calipers, ratios, common
support rules, balance reporting and validation. It also records what must not
be claimed.

---

## 0. Common definitions and estimands

### 0.1 Unit and analysis sets

- Unit: grid-event `(basin, grid_id, event_id)`.
- **Eligible set (A/C):** current event `event_assessable == 1`; immediately
  preceding event `event_assessable == 1`; prior recovery-window end strictly
  before current stress start (`prior_known_pre == 1`); inherited state known.
- **All-three set (B1):** eligible plus all three indicator recovery times
  valid (`all3_rec_time == 1`).
- **Phase-space set (B3):** all-three set plus at least 6 observed months in
  the 12 months before the current stress start and at least 3 observed months
  in the 6 months after the recovery window.

### 0.2 Primary exposure (pre-specified)

`D = 1` if the immediately preceding event did **not** achieve NDVI recovery
(`prev_recovery_achieved_ndvi == 0`), else `0`, among eligible events.

Rationale: NDVI is the vegetation-state indicator; prior non-recovery is
interpretable as an inherited vegetation recovery deficit; it is available for
all eligible events; and it is not defined from the current event.

**Sensitivity exposures (pre-specified, not substitutes):**

1. Prior all-three non-recovery (`prev_all3_recovered == 0`).
2. Prior none-recovered (all three prior indicators failed); rare, descriptive.
3. Prior NDVI persistent degradation (`prev_persistent_degradation_ndvi == 1`);
   near-saturated, descriptive only.
4. Prior NDVI slow recovery (`prev_rec_time_ndvi >= 4`) among prior recovered.
5. Continuous prior recovery debt (`prev_max_srri`), standardized within basin.

The primary exposure must be fixed before outcome analysis. Switching the
primary exposure after seeing outcome contrasts is prohibited.

### 0.3 Current-event severity (pre-specified)

`S = max_csi_stress` from Layer 0: the maximum CSI over the current event's
stress months. It is measured before the recovery window and is not derived
from the recovery outcome.

Sensitivity severity measures: stress duration in months; maximum aligned
NDVI/LST/soil-moisture anomaly during stress. Only one is primary.

### 0.4 Outcomes (pre-specified hierarchy)

**Primary outcome (A/C):** NDVI recovery completion
(`recovery_achieved_ndvi == 1`) and NDVI time-to-recovery (`rec_time_ndvi`).

**Secondary outcomes:**

- LST and soil-moisture completion and time-to-recovery.
- Recovery debt: current-event `max_srri` (maximum cumulative SRRI inside the
  window).
- Persistent degradation for each indicator.
- Multi-indicator recovery-time gap (Experiment B1).
- Multi-indicator discordance pattern (Experiment B2).

`recovery_failure` (the delayed/false/persistent composite) is **not** a
primary outcome because it is near-saturated (96.6–98.8%). It may be reported
descriptively as a component decomposition.

### 0.5 Censoring rules

- Binary completion: assessable events are observed 0/1. Non-assessable events
  are excluded from the primary complete-case estimate and analysed only in a
  sensitivity analysis with explicit censoring.
- Time-to-recovery: recovered events have an observed integer time (2–6
  months). Non-recovered assessable events are **administratively censored at
  6 months**, not failures with infinite time. Incomplete-window events are
  censored at the last observed window month.
- Never recode a censored event as a failure or as recovered.
- Report the number censored at each time and the reason.

### 0.6 Missingness rules

- No imputation.
- A missing baseline or observation remains missing.
- Complete-case analysis is primary; report the exact denominator and the
  excluded fraction for every model.
- Do not use an outcome-derived feature to predict the same outcome.

---

## 1. Experiment A — inherited deficit and subsequent drought response

### A1. Within-grid self-matching (high priority)

**Design.** For each grid with at least one eligible `D=1` event and at least
one eligible `D=0` event, match each `D=1` ("exposed") event to a `D=0`
("control") event in the **same grid**. This absorbs all stable geographical
differences, including unmeasured ones.

**Pre-specified matching:**

- Ratio: 1:1 nearest-neighbour, without replacement, primary.
- Caliper: `|S_exposed - S_control| <= 0.25 * SD_basin(S)`.
- Distance: absolute difference in `S`; ties broken by the smaller absolute gap
  in months between events, then by event date.
- Common support: an exposed event enters only if at least one eligible control
  remains within caliper.
- Sensitivity: 1:2 with replacement and caliper 0.5 SD (reported separately,
  never substituted for the primary).

**Balance reporting:** standardized mean difference (SMD) for `S`, stress
duration, gap since prior event, pre-event 12-month observed coverage, event
start month and year. Target `|SMD| < 0.10` after matching. Report the
distribution of `S` and the number of matched pairs. If balance fails, report
it; do not silently drop covariates.

**Feasibility evidence:** 1,192 grids have both D levels among eligible events;
1,343 `D=1` events occur in those grids; 376 `D=1` events have a same-grid
control within the 0.25 SD caliper. The self-match design is therefore
**possible but restricted in size**.

**Estimation:**

- Binary completion: conditional logistic regression or a paired risk
  difference with grid fixed effects; report risk difference and 95% CI.
- Time-to-recovery: discrete-time survival (months 2–6) with a grid fixed
  effect or a paired stratified Cox model; non-recovery censored at 6.
- Continuous debt (`max_srri`): paired difference or grid fixed-effects OLS.
- Persistent degradation: conditional logistic regression.

Clustering: grid. Do not treat matched pairs as independent across grids
without accounting for within-grid correlation.

### A2. Between-grid matched comparison

**Design.** Match each `D=1` event to `D=0` events in the same basin, because
basin is the coarsest stable geographic stratum. Between-grid matching is a
fallback for exposed events that cannot be self-matched; it is not a substitute
for A1 when a self-match exists.

**Pre-specified matching:**

- Ratio: 1:1 nearest-neighbour, without replacement, primary; 1:3 with
  replacement as sensitivity.
- Caliper: `|S_exposed - S_control| <= 0.25 * SD_basin(S)`.
- Exact strata: basin × S quintile × latitude quintile × longitude quintile.
  Latitude/longitude quintiles are computed within basin.
- Common support: exposed events outside strata containing at least one
  control are excluded and counted.
- Optional propensity score (sensitivity only): logistic `D ~ S +
  stress_duration + gap + latitude + longitude + pre12_obs`; caliper 0.2 SD of
  the logit; report overlap and SMDs. The propensity model is a design
  diagnostic, not an effect estimate.

**Balance reporting:** same covariates as A1, plus the flagged outcome-derived
Stage 3 aggregates (grid SRRI, AFRI, `lambda_r`) as **descriptive only**. Do
not claim they remove confounding.

**Feasibility evidence:** 2,102 of 2,103 `D=1` events (99.95%) have at least
one same-basin control within the 0.25 SD severity caliper; median candidate
controls 431; exact-cell support 2,096/2,103 (99.7%); Mahanadi 25/31 (80.6%).

**Estimation:** as A1, with basin fixed effects or cluster-robust standard
errors by basin and grid. Report both basin-specific and pooled estimates.

### A3. Outcome handling and reporting

- Report completion and time-to-recovery separately.
- Report right-censoring explicitly: for NDVI, 10,553 recovered / 2,570
  censored among 13,123 eligible.
- Report recovery debt (`max_srri`) and persistent degradation separately; do
  not collapse them into a single "failure" score.
- Report directional indicator-specific results; do not average NDVI, LST and
  soil moisture into a single recovery outcome without pre-specification.
- Multiplicity: NDVI completion and NDVI time-to-recovery are the two primary
  tests. Apply Holm correction to the secondary indicator family (LST and soil
  moisture completion/time). Report unadjusted estimates as well.

### A4. What A may and may not claim

- May claim: an **association** between prior NDVI non-recovery and subsequent
  recovery, conditional on measured severity and the matching design.
- May not claim: causation, a biological memory mechanism, or that the effect
  generalises beyond the six basins.
- May not interpret the between-grid comparison as controlling unmeasured
  stable geography; only A1 does that, and only for grids with both levels.

---

## 2. Experiment B — multi-indicator decoupling and trajectory asymmetry

### B1. Recovery-time gap (primary B component)

**Quantity:** `recovery_time_gap = max(rec_time_ndvi, rec_time_lst,
rec_time_sm) - min(...)` only where all three times are valid (all three
recovered). Discrete support 0–4 months.

**Analysis set:** all-three set (`all3_rec_time == 1`), n = 7,137 eligible.

**Model:** ordinal logistic regression of the gap category (0–4) on `D`, `S`
and `D×S`, with basin fixed effects and cluster-robust SE by grid. Report the
full distribution and the probability of gap ≥ 2 as a pre-specified summary.
Sensitivity: Poisson/negative-binomial count model; multinomial logit.

**Censoring/selection:** the all-three set is selected on recovery in all three
indicators (54.4% of eligible). Report the excluded patterns and do not
generalise the gap to events with discordant recovery. The discordance
patterns are analysed separately in B2.

### B2. Discordance patterns

**Quantity:** eight patterns: all recovered, none recovered, three
single-indicator patterns, three two-indicator patterns.

**Model:** multinomial logit of pattern on `D`, `S`, `D×S`, basin fixed
effects, cluster-robust SE. Report pattern probabilities and their
descriptive distribution. Do not collapse "any failure" and "all failure".

### B3. Phase-space loops and hysteresis-like asymmetry (exploratory)

**Design:** For each phase-space event, standardize each indicator using the
grid's pre-event mean and SD (or within-grid seasonal z-scores), and construct
the trajectory in the three-indicator space over:

- pre-event 12 months,
- recovery window (up to 6 months),
- post-window 6 months.

Compute descriptive loop geometry (signed area, centroid shift, return
distance) and compare pre-event vs post-recovery state. Require at least 6
pre-event and 3 post-window observed months (7,137 candidates).

**Pre-specified caution:**

- Standardization is not innocuous; report results under z-score and
  percentile normalization.
- The panel is 20 years; a "loop" is a descriptive trajectory, not evidence of
  a stable attractor.
- No claims of tipping points, irreversibility, regime shifts or alternative
  stable states.
- B3 is **exploratory only**; it must not be reported as a hypothesis test of
  hysteresis.

---

## 3. Experiment C — severity × inherited state model

### C1. Primary model

Pre-specified linear probability / OLS specification:

```
Y_i = beta0 + beta1 S_i + beta2 D_i + beta3 (S_i × D_i)
      + controls_i + basin_FE + epsilon_i
```

where `Y` is one of the pre-specified outcomes (NDVI completion as the primary
binary outcome; `max_srri` as the primary continuous outcome). For binary `Y`,
use a linear probability model for interpretability or logistic regression for
the primary estimand; do not mix them without labelling.

### C2. Controls (pre-specified and leakage-audited)

Primary controls must be measured strictly before the current event:

- current stress duration (structural severity),
- event start calendar month (season),
- months since prior recovery-window end (gap),
- pre-event 12-month mean aligned z-scores for NDVI, LST and soil moisture,
- pre-event 12-month observed coverage,
- basin fixed effect.

**Prohibited as primary controls:** Stage 3 `srri`, `failure_frequency`,
`stress_frequency`, `true_recovery_duration`, `afri`, `lambda_r`, `cluster`
membership derived from those outcomes. They are computed from the same Layer
1 outcomes and would introduce outcome-derived leakage/collider bias.

Sensitivity only: add grid fixed effects (within-grid model) and the flagged
Stage 3 aggregates, with an explicit leakage caveat.

### C3. Support and functional form

- Report the distribution of `S` by `D`, the overlap coefficient and the
  S-quintile × D counts. Do not extrapolate outside common support.
- Pre-specify a linear `S` term; test nonlinearity with restricted cubic
  splines (3–4 knots) as a sensitivity. Do not choose the functional form from
  the outcome.
- Report the `D×S` interaction with a CI. It is **exploratory** and must not be
  interpreted as a significant moderation effect unless the pre-specified
  multiplicity-adjusted test supports it.

### C4. Inference

- Cluster-robust standard errors by grid (and two-way by basin × grid in
  sensitivity).
- Report effect sizes and 95% CIs; do not report "significant" as a binary
  verdict without the pre-specified test.
- No causal language. The model is an association model with measured
  confounders only.

### C5. Feasibility evidence and restrictions

- 13,123 eligible events; complete cases for `S`, `D` and NDVI outcome = 13,123
  (100%); grid baseline covariate available for 13,123 (100%).
- `S` overlap coefficient by basin 0.742–0.922; all five S quintiles contain
  both D levels in every basin (Mahanadi has only 31 D1 events).
- Minimum detectable difference for the main binary effect is about
  2.65–2.74 percentage points (between-grid, pooled, 80% power, alpha 0.05).
  The crude NDVI contrast is 3.29 percentage points; LST and soil moisture are
  in the opposite direction (−1.10 and −3.56 points). The interaction is
  underpowered and is exploratory.

---

## 4. Experiment D — validation, holdout and negative controls

### D1. Model comparison

- Baseline model: current-event-only (`S` + controls).
- Added-state model: baseline + `D` (+ `D×S` if pre-specified).
- Compare out-of-sample discrimination/calibration for binary outcomes (AUC,
  Brier score, calibration slope/intercept) and out-of-sample error for
  continuous outcomes (RMSE, MAE).
- Report the incremental change with a bootstrap CI. Do not select the model
  on the test set.

### D2. Temporal holdout

- Primary split: train events with start year ≤ 2012, test > 2012.
- Feasibility: 6,827 train / 6,296 test; D1 1,120 / 983.
- Sensitivity splits: ≤ 2010 / > 2010 (5,672 / 7,451) and ≤ 2014 / > 2014
  (8,168 / 4,955). Pre-specify the primary split before analysis.
- No event may contribute both prior-state and outcome information across the
  split in a way that leaks the outcome. Within a grid, a test event's prior
  event may be in the training period; this is allowed only because the prior
  state is observed before the test event. Document it.

### D3. Leave-one-basin-out (LOLO)

- Train on five basins, test on the held-out basin; repeat six times.
- Feasibility: held-out sizes 454–4,686 eligible events.
- Report per-basin metrics and the pooled out-of-fold metrics.
- Flag Mahanadi as a limited-AOI pilot; do not treat it as a full-basin
  validation.
- Do not interpret LOLO as geographic generalisation beyond these six basins.

### D4. Negative controls and placebo tests

Pre-specify at least two:

1. **Permutation negative control:** permute `D` within basin, refit the full
   pipeline, and repeat (e.g., 200 permutations). The observed incremental
   performance should lie in the central part of the permutation distribution.
   Feasibility: all basins have both D levels and ≥100 eligible events except
   Mahanadi (31 D1), which is descriptive only.
2. **Future-state placebo:** use the **next** event's inherited state to
   predict the current outcome. This should be null; a positive result
   indicates temporal leakage or a shared latent trend. Feasibility: 4,252
   eligible events have a next assessable event (Mahanadi 88).
3. Optional **temporal placebo:** randomly shift event dates within grid and
   refit; use only if it preserves the event-window structure.

### D5. Leakage audit

- Verify every predictor is measured before the current event start.
- Exclude `max_rdi`, `max_srri`, recovery flags, current-event failure flags
  and all Stage 3 outcome-derived aggregates from the primary model.
- Verify that the outcome is not used to construct `D`, `S` or any control.
- Report the audit as a table in the Prompt 2 output.

---

## 5. Pre-specified decision rules used in Prompt 1

These rules were used to classify each component. They are not a substitute
for the scientific judgement in the report.

| Decision | Operational rule applied |
|---|---|
| **Feasible** | ≥500 exposed events, ≥80% outcome availability, ≥90% common support, clean pre-event controls available. |
| **Feasible with restrictions** | 100–500 exposed events, or 70–90% common support, or reliance on between-grid matching, or outcome/control limitations that require explicit restriction. |
| **Exploratory only** | <100 exposed events in a required cell, or a selected/derived outcome, or an interaction/phase-space question that the design cannot identify. |
| **Not feasible** | <50 exposed events, no pre-event exposure, no outcome, or a claim (causation, tipping) that the data cannot support. |

Applied results:

- A: 2,103 exposed events and 99.7% support, but only 376 within-grid
  caliper-matched exposed events and small/inconsistent crude contrasts →
  **Feasible with restrictions**; A1 is the high-priority but size-limited
  design, A2 is the powered fallback.
- B1: 7,137 all-three recovery times, clean discrete gap → **Feasible with
  restrictions** (selection on all-three recovery; discrete support).
- B3: 7,137 phase-space candidates but loop geometry is not identified →
  **Exploratory only**; tipping/irreversibility → **Not feasible**.
- C: 13,123 complete cases, high overlap, but observational and no clean
  exogenous controls; interaction underpowered → **Feasible with
  restrictions** for the associational main-effect model; interaction
  **Exploratory only**; causal claim **Not feasible**.
- D: temporal holdout, LOLO and negative controls all available; Mahanadi
  pilot and six-basin limit → **Feasible with restrictions**; incremental
  predictive/causal claim **Exploratory only / Not feasible**.

---

## 6. Prohibited analyses and claims

- No causal claim from A, C or D.
- No tipping-point, irreversibility, regime-shift or alternative-stable-state
  claim from B3.
- No use of `recovery_failure` as a primary binary outcome.
- No imputation of missing indicators, baseline values or events.
- No treating right-censored events as failures.
- No switching the primary exposure, outcome, caliper or split after seeing
  results.
- No use of Stage 3 outcome-derived aggregates as leakage-free controls.
- No claim that the six basins represent all of India or all semi-arid
  regions.
- No claim that Mahanadi is full-basin coverage.

---

## 7. Reproduction

From the repository root:

```bash
.venv/bin/python results/research_extensions/recovery_memory/feasibility_diagnostics/compute_feasibility.py
```

The script reads only the immutable corrected outputs and writes only inside
`results/research_extensions/recovery_memory/feasibility_diagnostics/`. It
does not modify, move or overwrite any baseline file.
