# Recovery Memory & Twin-Drought — Feasibility Report

**Task:** Prompt 1 of 2 — evidence-based feasibility assessment for the REBOUND
research extension "Recovery Memory & Twin-Drought".

**Status:** Feasibility only. No experiment was implemented, no effect was
estimated, no causal claim is made, and no baseline output was modified.

**Repository scope:** all work is under
`results/research_extensions/recovery_memory/`. The corrected Layer 0/1 v2,
Stage 3/4/5 outputs and all application files are treated as immutable inputs.

**Observation period:** 2001-01 to 2020-12 (240 contiguous months per basin).

---

## 1. Executive decision summary

| Component | Decision | Decisive evidence | Principal restriction |
|---|---|---|---|
| **A. Inherited deficit → subsequent drought response** | **Feasible with restrictions** | 102,294 grid-events; 37,963 assessable; 13,123 eligible prior-known/current-assessable events; 2,103 inherited-deficit (D1) and 11,020 no-deficit (D0) events; 99.7% between-grid common support; 1,192 within-grid blocks with both levels | Within-grid self-matching is size-limited (376 D1 with the 0.25 SD severity caliper); crude contrasts are small and indicator-inconsistent; no exogenous environmental covariates; the composite `recovery_failure` outcome is near-saturated and unusable as primary |
| **A1. Within-grid self-matching (high priority)** | **Feasible with restrictions** | 1,192 grids with both D levels; 1,343 D1 events in those grids; 376 D1 events with a same-grid control within the 0.25 SD caliper | Only ~18% of D1 events are caliper-matched within grid; minimum detectable difference ≈8.1–8.4 percentage points in a 1:1 paired design |
| **A2. Between-grid matched comparison** | **Feasible** | 2,102/2,103 D1 events (99.95%) have a same-basin control within the 0.25 SD caliper; median 431 candidate controls; exact-cell support 2,096/2,103 (99.7%) | Matching controls observed location and pre-event history, not unmeasured stable geography |
| **B1. Multi-indicator recovery-time gap** | **Feasible with restrictions** | 7,137 eligible events with all three recovery times; gap support 0–4 months, median 2, mean 1.91, SD 1.32 | Selected on recovery in all three indicators (54.4% of eligible); discrete bounded outcome |
| **B2. Multi-indicator discordance** | **Feasible with restrictions** | All 13,123 eligible events have all three completion outcomes; 8 mutually exclusive patterns with non-trivial counts | Descriptive/multinomial; multiple testing across patterns |
| **B3. Phase-space loops / hysteresis-like asymmetry** | **Exploratory only** | 7,137 phase-space candidates with ≥6 pre-event and ≥3 post-window observed months; complete-case monthly trajectories | Loop geometry depends on normalization and window choice; the design cannot identify an attractor or a stable state |
| **B4. Tipping / irreversibility claims** | **Not feasible** | 20-year observational panel; no mechanistic or long-term recovery data; no exogenous perturbation | The data cannot support a tipping-point or irreversibility claim |
| **C. Severity × inherited-state model (main effect)** | **Feasible with restrictions** | 13,123 complete cases for S, D and NDVI outcome; S overlap 0.742–0.922; all five S quintiles contain both D levels in every basin; pre-event controls constructible | Observational association only; Stage 3 AFRI/SRRI/failure-frequency are outcome-derived and cannot serve as clean controls; no unmeasured-confounder control |
| **C. S × D interaction** | **Exploratory only** | D1 = 2,103; interaction cells are supported but sparse in Mahanadi (31 D1) | Interaction is underpowered and not identified as a causal moderation effect |
| **D. Validation harness (temporal holdout, LOLO, negative controls)** | **Feasible with restrictions** | Temporal split 6,827 train / 6,296 test (D1 1,120 / 983); six LOLO folds of 454–4,686 events; permutation and future-state placebos available | Only six basins; Mahanadi is a limited-AOI pilot; incremental predictive value is likely small |
| **D. Causal or universal geographic claim** | **Not feasible** | Observational design; no randomisation; six basins only | Prohibited |

**Bottom line:** the extension is **scientifically executable** with the
existing outputs, but it must be framed as a **restricted, associational,
multi-indicator study**. The strongest design is the within-grid self-match,
and it is materially smaller than the between-grid pool. The data can support a
careful test of whether prior recovery state is associated with subsequent
recovery beyond current severity; they cannot support causal, tipping or
universal claims.

---

## 2. What was inspected

All inputs are read-only, corrected outputs:

- Layer 0 aligned/event panels:
  `results/corrected/phase5-v1/<basin>-layer0[-rerun]/<basin>/layer0_stress_events.csv`
  and `layer0_stress.csv` (six basins; Mahanadi and Narmada use the rerun).
- Layer 1 v2:
  `results/corrected/layer1-v2-final/<basin>/grid_month_recovery.csv`,
  `recovery_event_summary.csv`, `basin_monthly_srri.csv`,
  `indicator_diagnostics.csv`, `run_manifest.json`,
  `SCIENTIFIC_CHOICES.md`.
- Stage 3:
  `results/corrected/stage3-v2-final/stage3_grid_features.csv`.
- Stage 4 coverage:
  `results/corrected/stage4-v2-final/missingness_coverage.csv`.
- Stage 5 comparison:
  `results/corrected/stage5-v2-final/stage5_basin_comparison.csv`.

The full input/output SHA-256 manifest is in `provenance_manifest.json`.

### 2.1 Data integrity

Seventeen integrity checks passed (`feasibility_diagnostics/data_integrity_checks.csv`):

- Event keys are unique by `(basin, grid_id, event_id)`.
- Every event has exactly three indicator rows.
- Stress start/end and recovery windows are identical across the three
  indicator rows.
- Event order is monotonic with `event_id` within grid.
- The prior recovery-window end is strictly before the current stress start in
  100% of eligible events (no temporal leakage).
- `observation_available == 1` implies a complete NDVI/LST/soil-moisture
  triple in 100% of observed grid-months.
- All recovery-window rows are observed and complete-case.
- SRRI equals the unweighted mean of the three RDIs to machine precision
  (max absolute error 3.6e-15).
- In-window SRRI availability is 99.76%; the remaining 0.24% is missing
  baseline/observation, not zero.
- Recovery times are within 2–6 months when defined and match
  `recovery_achieved` exactly.
- All eligible events have D and current severity known.
- Stage 3 covariate merge covers 100% of eligible events.

The SRRI missingness is a real policy consequence (propagate), not an
imputation failure. The panel is complete-case by construction; it does not
have indicator-specific missingness within an observed month.

---

## 3. Event chronology and eligibility waterfall

The data contain **102,294 grid-events** across **14,573 grids** (14,624 Stage 3
grids; 51 grids have no stress event). Mean events per grid ≈7.0; mean
assessable events per grid ≈2.6; mean eligible A/C events per grid ≈0.9.

An event is **assessable** only with a stress end, a full 6-month recovery
window and at least one observed post-window non-stress month. Of 102,294
events, **37,963 (37.1%)** are assessable. The dominant losses are incomplete
windows (27.8%) and no stress end (26.5%), both forms of right-censoring.

An event enters the prior-state design only if the **immediately preceding
event in the same grid is assessable and its recovery-window end is before the
current stress start**. This yields **29,096 prior-known events**. Requiring the
current event to be assessable yields the **eligible A/C set of 13,123 events
(45.1% of prior-known events)**.

### Table 3.1 — Sample-size waterfall

| Basin | Grids | Grid-events | Assessable | Prior-known | Eligible A/C | D1 (prior NDVI non-recovery) | D0 | D prevalence |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Godavari | 1,384 | 10,342 | 4,373 | 3,239 | 1,400 | 274 | 1,126 | 19.6% |
| Kaveri | 3,455 | 23,883 | 11,454 | 9,168 | 4,686 | 688 | 3,998 | 14.7% |
| Krishna | 2,508 | 17,781 | 7,091 | 5,189 | 2,518 | 401 | 2,117 | 15.9% |
| Narmada | 4,544 | 33,173 | 9,655 | 7,218 | 2,621 | 540 | 2,081 | 20.6% |
| Sabarmati | 1,631 | 8,066 | 3,237 | 2,500 | 1,444 | 169 | 1,275 | 11.7% |
| Mahanadi (pilot) | 1,102 | 9,049 | 2,153 | 1,782 | 454 | 31 | 423 | 6.8% |
| **Pooled** | **14,624** | **102,294** | **37,963** | **29,096** | **13,123** | **2,103** | **11,020** | **16.0%** |

Source: `feasibility_diagnostics/sample_size_waterfall.csv`,
`sample_size_and_coverage.csv`.

### 3.2 Censoring after the prior event is known

Among the 29,096 prior-known events, **15,973 (54.9%)** do not produce a current
assessable outcome:

| Reason | n | % of prior-known |
|---|---:|---:|
| Incomplete recovery window | 8,310 | 28.6% |
| No stress end | 5,121 | 17.6% |
| No recovery window | 2,108 | 7.2% |
| Insufficient post-window follow-up | 434 | 1.5% |
| **Assessable (eligible)** | **13,123** | **45.1%** |

These are not missing outcomes to be discarded silently; they are right-censored
or structurally incomplete events. The primary complete-case analysis must
report this 54.9% loss. A sensitivity survival analysis can use the censored
events with explicit censoring times, but the censoring is informative if it
relates to event length or record boundaries; that must be examined in Prompt 2.

---

## 4. Outcomes: what is usable and what is saturated

The Layer 1 event summary provides three conceptually different outcome
families. They must not be collapsed.

### Table 4.1 — Indicator outcomes among the 13,123 eligible events

| Indicator | Recovered | Not recovered / censored in time-to-event | Recovery time available | Persistent degradation | False recovery | Composite `recovery_failure` |
|---|---:|---:|---:|---:|---:|---:|
| NDVI | 10,553 (80.4%) | 2,570 (19.6%) | 10,553 | 10,000 (76.2%) | 8,609 (65.6%) | 12,787 (97.4%) |
| LST | 10,418 (79.4%) | 2,705 (20.6%) | 10,418 | 10,932 (83.3%) | 9,066 (69.1%) | 12,962 (98.8%) |
| Soil moisture | 10,297 (78.5%) | 2,826 (21.5%) | 10,297 | 8,498 (64.8%) | 8,640 (65.8%) | 12,676 (96.6%) |

Source: `feasibility_diagnostics/indicator_outcomes.csv`.

**Key finding 1 — the composite failure flag is near-saturated.** Because
`recovery_failure = delayed OR false OR persistent`, and both false recovery
and persistent degradation are common, the composite is 96.6–98.8% among
eligible events. It has almost no variation and **cannot be a primary binary
outcome**. The usable outcomes are:

- **recovery completion** (`recovery_achieved`), 78.5–80.4% recovered;
- **time-to-recovery** (2–6 months), defined only for recovered events;
- **recovery debt** (`max_srri`, continuous);
- **persistent degradation** (high prevalence, 64.8–83.3%, but non-degenerate);
- **false recovery** (high prevalence; interpretable as a separate failure mode).

**Key finding 2 — non-recovery is not missing.** An assessable event that does
not recover is an observed failure for completion and an administrative
censoring at 6 months for time-to-recovery. It must not be dropped or treated as
an event beyond 6 months.

**Key finding 3 — recovery times are discrete.** The stable-run requirement is
2 consecutive months, so observed recovery times are integers 2–6. This
supports discrete-time survival or ordinal models, not a continuous normal
model.

---

## 5. Experiment A — inherited deficit and subsequent response

### 5.1 Exposure definition and sensitivity

The primary exposure is **prior NDVI non-recovery**: the immediately preceding
assessable event did not achieve NDVI recovery. It is present in 2,103 of 13,123
eligible events (16.0%). Alternative definitions change the prevalence and the
crude contrast materially:

| Exposure definition | D1 prevalence | Crude NDVI non-recovery D1 | D0 | Risk difference |
|---|---:|---:|---:|---:|
| Prior NDVI non-recovery (primary) | 16.0% | 22.35% | 19.06% | +3.29 pp |
| Prior all-three non-recovery | 41.1% | 21.00% | 18.59% | +2.41 pp |
| Prior none recovered | 0.9% | 24.58% | 19.54% | +5.04 pp |
| Prior NDVI persistent degradation | 84.6% | 19.25% | 21.41% | −2.16 pp |
| Prior NDVI slow recovery (≥4 months) | 34.0% | 18.62% | 19.28% | −0.66 pp |
| Prior max SRRI above median | 50.0% | 19.97% | 19.20% | +0.77 pp |

Source: `feasibility_diagnostics/exposure_definition_sensitivity.csv`.

These are **descriptive crude contrasts only**. They are not inferential and
must not be interpreted as effects. Their value here is to show that the
exposure definition is a genuine scientific choice: the primary definition is
rare (16%), the all-three definition is more common (41%), and the persistent
degradation definition is nearly saturated and even reverses sign. Prompt 2 must
fix the primary exposure before estimation.

The continuous exposure `prev_max_srri` is available for all 13,123 eligible
events. Its distribution is right-skewed (pooled mean 0.455, SD 0.576, median
0.287, p75 0.628, max 9.88) and separates the binary D groups as expected
(pooled SMD 0.377; per-basin 0.08–1.00). It is a legitimate secondary exposure,
but it is strongly related to the binary definition and must not be presented as
independent evidence.

### 5.2 Current-event severity

`S = max_csi_stress` is available for 100% of eligible events. Its distribution
is comparable between D groups (pooled SMD −0.093; D1 mean 1.271, D0 mean 1.301;
SD 0.307 vs 0.337). Stress duration (SMD −0.028), gap since the prior event
(SMD −0.075), latitude (0.062), longitude (0.018) and pre-event observed
coverage (0.048) are also reasonably balanced before matching. This is good for
matching feasibility.

By contrast, the outcome-derived Stage 3 aggregates separate the groups:
grid SRRI SMD +0.156, AFRI +0.195, `lambda_r` +0.138. These are **not clean
pre-event covariates** and must not be used as primary matching/control
variables.

### 5.3 Between-grid common support

Between-grid matching has ample support:

- 2,102 of 2,103 D1 events (99.95%) have at least one same-basin D0 event
  within the 0.25 SD severity caliper.
- Median candidate controls per D1 event: 431.
- Exact-cell support (basin × S quintile × latitude quintile × longitude
  quintile): 2,096/2,103 (99.7%).
- Mahanadi is the exception: 25/31 (80.6%) exact-cell support, with only 31 D1
  events.

Source: `feasibility_diagnostics/experiment_a_matching_support.csv`.

This means a between-grid matched comparison is **operationally feasible** in
five basins. It does not mean it controls unmeasured stable geography; only the
within-grid design does that.

### 5.4 Within-grid self-matching

The high-priority within-grid design is feasible but smaller:

- 1,192 grids contain both D levels among eligible events.
- 3,284 eligible events occur in those grids, of which 1,343 are D1.
- With the pre-specified 0.25 SD severity caliper, only **376 D1 events** have
  a same-grid D0 control.

Per basin:

| Basin | Grids with both levels | D1 in those grids | D1 with same-grid caliper |
|---|---:|---:|---:|
| Godavari | 155 | 185 | 42 |
| Kaveri | 436 | 492 | 149 |
| Krishna | 235 | 258 | 68 |
| Narmada | 262 | 288 | 76 |
| Sabarmati | 92 | 108 | 38 |
| Mahanadi | 12 | 12 | 3 |
| **Pooled** | **1,192** | **1,343** | **376** |

The within-grid design is therefore **restricted but real**. It should be the
primary causal-adjacent design where it exists, with the between-grid matched
comparison as the powered fallback. A 1:2-with-replacement or 0.5 SD caliper
sensitivity may increase the matched set, but it must not replace the primary
0.25 SD / 1:1 specification.

### 5.5 Detectability

Simple two-proportion arithmetic (alpha 0.05 two-sided, 80% power, no
clustering, no multiplicity) gives:

| Design | n exposed | n unexposed | Baseline non-recovery | Minimum detectable difference |
|---|---:|---:|---:|---:|
| Between-grid pooled, NDVI | 2,103 | 11,020 | 19.6% | 2.65 pp |
| Between-grid pooled, LST | 2,103 | 11,020 | 20.6% | 2.70 pp |
| Between-grid pooled, soil moisture | 2,103 | 11,020 | 21.5% | 2.74 pp |
| Within-grid caliper, 1:1, NDVI | 376 | 376 | 19.6% | 8.11 pp |
| Within-grid caliper, 1:1, LST | 376 | 376 | 20.6% | 8.27 pp |
| Within-grid caliper, 1:1, soil moisture | 376 | 376 | 21.5% | 8.40 pp |

Source: `feasibility_diagnostics/detectability_mdd.csv`. This is a design
diagnostic, not a power calculation for the actual clustered/matched design.

The between-grid design can detect moderate effects of ~2.7 pp. The within-grid
caliper design can detect only large effects (~8 pp). The crude NDVI contrast is
+3.29 pp, close to the between-grid MDD; LST and soil moisture are in the
opposite direction. The study is therefore **feasible but not comfortably
powered for small or indicator-heterogeneous effects**.

### 5.6 Experiment A decision

**Feasible with restrictions.**

- A2 (between-grid) is operationally feasible and adequately supported.
- A1 (within-grid) is the stronger design but limited to 376 caliper-matched D1
  events; it is best reported as the high-priority primary design with an
  explicit power limitation.
- The primary outcome must be recovery completion and/or time-to-recovery, not
  the saturated composite.
- The primary exposure must be fixed in advance; the 16% NDVI definition and the
  41% all-three definition are both defensible, but they answer different
  questions.
- No causal claim. Report associations with CIs, matched balance, common
  support and censoring.

---

## 6. Experiment B — multi-indicator decoupling and trajectory asymmetry

### 6.1 Recovery-time gap (B1)

Among the 13,123 eligible events, **7,137 (54.4%)** have all three recovery
times. The gap `max − min` is discrete 0–4 months:

| Gap (months) | n | % of all-three |
|---|---:|---:|
| 0 | 1,323 | 18.5% |
| 1 | 1,559 | 21.8% |
| 2 | 1,737 | 24.3% |
| 3 | 1,496 | 21.0% |
| 4 | 1,022 | 14.3% |

Pooled mean 1.91, median 2, SD 1.32. Per-basin medians are 2; means range
1.70–2.08. Source:
`feasibility_diagnostics/recovery_time_gap_distribution.csv`,
`experiment_b_recovery_gap.csv`.

The all-three set is selected on recovery in all three indicators. It excludes
the discordant events, which are scientifically important. The gap should not be
generalised to all droughts.

### 6.2 Discordance patterns (B2)

Across all 13,123 eligible events:

| Pattern | n | % |
|---|---:|---:|
| All three recovered | 7,137 | 54.4% |
| None recovered | 349 | 2.7% |
| NDVI only | 346 | 2.6% |
| LST only | 345 | 2.6% |
| Soil moisture only | 726 | 5.5% |
| NDVI + LST | 1,786 | 13.6% |
| NDVI + soil moisture | 1,284 | 9.8% |
| LST + soil moisture | 1,150 | 8.8% |

Single-indicator discordance is 10.8%; two-indicator recovery is 32.2%. This is
real variation, not a missingness artefact: the panel is complete-case, so every
observed event has all three indicators. The discordance therefore reflects
different recovery timing/response, not different data availability.

### 6.3 Phase-space candidates (B3)

All 7,137 all-three events meet the minimum pre/post observation requirement
(at least 6 observed months in the 12 months before the current stress start
and at least 3 observed months in the 6 months after the recovery window). In
the all-three assessable pool, median pre-event coverage is 12 of 12 months and
median post-window coverage is 6 of 6; 65% of these events have all 12
pre-event months observed. The monthly trajectories are therefore
constructible.

However, phase-space loop geometry is not identified by this design. The panel
has 20 years, no experimental perturbation, and a repeated-measures structure;
the "loop" is a descriptive path in a normalized indicator space. Results will
depend on normalization (z-score vs percentile), window length and indicator
direction. It cannot support a claim of hysteresis, an alternative stable state,
a tipping point or irreversibility.

### 6.4 Experiment B decision

- **B1 recovery-time gap:** **Feasible with restrictions** (7,137 events;
  discrete 0–4 support; selection on all-three recovery).
- **B2 discordance:** **Feasible with restrictions** (all 13,123 events; 8
  patterns; descriptive/multinomial).
- **B3 phase-space loops:** **Exploratory only**.
- **B4 tipping/irreversibility:** **Not feasible**.

---

## 7. Experiment C — severity × inherited-state model

### 7.1 Support

The eligible set provides 13,123 complete cases for `S`, `D` and the NDVI
outcome. The continuous prior-SRRI exposure is available for all 13,123. Current
severity `S` has high overlap between D groups:

| Basin | S mean D1 | S mean D0 | Overlap coefficient | S quintiles with both levels |
|---|---:|---:|---:|---:|
| Godavari | 1.251 | 1.205 | 0.867 | 5/5 |
| Kaveri | 1.428 | 1.484 | 0.914 | 5/5 |
| Krishna | 1.188 | 1.205 | 0.902 | 5/5 |
| Narmada | 1.179 | 1.189 | 0.922 | 5/5 |
| Sabarmati | 1.167 | 1.184 | 0.893 | 5/5 |
| Mahanadi | 1.228 | 1.217 | 0.742 | 5/5 |
| **Pooled** | **1.271** | **1.301** | **0.962** | **5/5** |

Source: `feasibility_diagnostics/experiment_c_support.csv`,
`severity_support_grid.csv`.

The model is estimable. The interaction is supported across S quintiles, but
D1 is only 2,103 events and Mahanadi has 31 D1 events, so interaction estimates
will be imprecise.

### 7.2 The control-variable problem

This is the central restriction for Experiment C. The corrected outputs contain
no exogenous environmental covariate table (aridity, elevation, land cover,
irrigation, management). The available Stage 3 grid features are **computed from
the same Layer 1 recovery outcomes**:

- `srri`, `rdi_*`: debt outcomes;
- `failure_frequency`, `stress_frequency`, `true_recovery_duration`: outcome
  summaries;
- `afri = lambda_r * curvature * mean(RDI percentiles)` and `lambda_r`:
  outcome-derived, partly circular;
- `cluster`: clusters on those features.

Using these as primary controls would be outcome-derived leakage and could
induce collider bias. The primary model must therefore use **pre-event**
controls only:

- current stress duration;
- event start month (season);
- gap since the prior recovery-window end;
- pre-event 12-month mean aligned NDVI/LST/soil-moisture z-scores;
- pre-event observed coverage;
- basin fixed effect.

These are available. Pre-event coverage is high (median 12/12 observed months),
and the aligned z-scores exist in Layer 0. A within-grid fixed-effects
sensitivity model is also available for the 1,192 grids with both D levels.

### 7.3 Power and interpretation

The main-effect MDD is ~2.65–2.74 pp (between-grid, pooled, ignoring clustering
and multiplicity). The crude NDVI contrast is +3.29 pp; LST and soil moisture are
−1.10 and −3.56 pp. The interaction is underpowered and should be reported as
exploratory with a CI, not as a significance verdict.

### 7.4 Experiment C decision

- **Main-effect associational model:** **Feasible with restrictions**.
- **S × D interaction:** **Exploratory only**.
- **Causal interpretation:** **Not feasible**.

Restrictions: pre-event controls only; cluster-robust inference by grid/basin;
no extrapolation outside common support; no causal language; report the
outcome-derived-covariate audit.

---

## 8. Experiment D — validation, holdout and negative controls

### 8.1 Temporal holdout

Using a pre-specified 2012 split:

- train (start year ≤2012): **6,827** events, D1 1,120;
- test (>2012): **6,296** events, D1 983.

Sensitivity splits are available (≤2010: 5,672 / 7,451; ≤2014: 8,168 / 4,955).
The split is feasible in every basin, though Mahanadi has only 18 D1 training
and 13 D1 test events.

### 8.2 Leave-one-basin-out

Six folds with held-out eligible sizes:

| Held-out basin | Test n | Training n (other five) |
|---|---:|---:|
| Godavari | 1,400 | 11,723 |
| Kaveri | 4,686 | 8,437 |
| Krishna | 2,518 | 10,605 |
| Narmada | 2,621 | 10,502 |
| Sabarmati | 1,444 | 11,679 |
| Mahanadi (pilot) | 454 | 12,669 |

LOLO is feasible, but six folds give unstable estimates. It is a
transportability check within these six basins, not a geographic generalisation
test.

### 8.3 Negative controls and placebo

- **Permutation:** all basins have both D levels; permutation is feasible in
  five basins and descriptive only in Mahanadi (31 D1).
- **Future-state placebo:** 4,252 eligible events have a next assessable event
  (Mahanadi 88). This is feasible pooled but sparse in Mahanadi.
- **Temporal placebo:** feasible if event-window structure is preserved; must be
  pre-specified.

### 8.4 Leakage audit

The audit must confirm:

- no current-event outcome (recovery flag, RDI, SRRI, failure flag) is a
  predictor;
- no Stage 3 outcome-derived aggregate is a primary predictor;
- `D` uses only the prior event and is known before the current stress start;
- `S` uses only current-event stress months;
- the temporal split does not use future outcomes to construct training
  features.

The data integrity check already confirms that the prior recovery-window end is
strictly before the current stress start in 100% of eligible events.

### 8.5 Experiment D decision

**Feasible with restrictions** for the validation harness. The incremental
predictive value of inherited state is **Exploratory only** because the expected
effect is small and the six-basin LOLO is unstable. Causal/universal claims are
**Not feasible**.

---

## 9. Descriptive outcome context (not an effect estimate)

These crude rates are included only to show the scale of variation and to
document why the study is power-limited. They are **not** inferential results
and must not be reported as findings.

| Indicator | Non-recovery D1 | Non-recovery D0 | Crude risk difference |
|---|---:|---:|---:|
| NDVI | 22.35% | 19.06% | +3.29 pp |
| LST | 19.69% | 20.79% | −1.10 pp |
| Soil moisture | 18.54% | 22.11% | −3.56 pp |

The indicator directions are not consistent. This is scientifically important:
a single composite recovery outcome could mask opposing indicator responses. The
analysis should be multi-indicator and pre-specified, not a single pooled
"recovery" score.

---

## 10. Restrictions, threats to validity and what the data cannot support

1. **Observational design.** Prior recovery state is not randomized. Grids with
   a prior deficit may differ in land use, management, vegetation composition,
   disturbance history or unobserved water access.
2. **Selection into assessability.** Only 37.1% of events are assessable and
   45.1% of prior-known events are eligible. If assessability relates to event
   severity or recovery, the analysis set is selected. This must be reported and
   sensitivity-tested with censored-event models.
3. **Exposure-definition sensitivity.** The primary NDVI definition gives 16.0%
   D1; the all-three definition gives 41.1%; the persistent-degradation
   definition is 84.6% and reverses the crude sign. The exposure must be fixed
   in advance and the alternatives reported as sensitivity.
4. **Outcome saturation.** The composite `recovery_failure` is 96.6–98.8%; it
   cannot be a primary binary outcome.
5. **No clean exogenous covariates.** Stage 3 features are outcome-derived;
   between-grid matching controls location and observed history, not unmeasured
   stable geography or environment.
6. **Power.** Between-grid MDD ~2.7 pp; within-grid caliper MDD ~8 pp. The
   observed crude NDVI contrast is near the between-grid MDD; the interaction is
   underpowered.
7. **Six basins, one pilot.** Mahanadi is a 1,102-grid limited-AOI pilot. Kaveri
   excludes 8 soil-moisture-incomplete grids. Results are not universal.
8. **Recovery time is discrete and conditional.** Time-to-recovery is observed
   only for recovered events; non-recovered events are censored at 6 months.
   The all-three gap is selected on recovery in all three indicators.
9. **Phase-space geometry is normalization-dependent.** Loop area/orientation
   is not a mechanistic measurement and cannot identify a stable state.
10. **Multiplicity.** Three indicators, multiple outcomes and multiple
    validation splits create a real multiple-testing risk. A pre-specified
    primary outcome/exposure and a correction for secondary families are
    required.
11. **No causal, tipping or irreversibility claim.** The data cannot support
    these claims.

---

## 11. Final per-component decisions

| Component | Decision |
|---|---|
| A. Inherited deficit → subsequent response (overall) | **Feasible with restrictions** |
| A1. Within-grid self-matching | **Feasible with restrictions** (376 caliper-matched D1; 1,192 grids with both levels) |
| A2. Between-grid matched comparison | **Feasible** (99.95% caliper support) |
| A causal interpretation | **Not feasible** |
| B1. Recovery-time gap | **Feasible with restrictions** (7,137 events; discrete 0–4) |
| B2. Multi-indicator discordance | **Feasible with restrictions** (13,123 events; 8 patterns) |
| B3. Phase-space loops / hysteresis-like asymmetry | **Exploratory only** |
| B4. Tipping / irreversibility | **Not feasible** |
| C. Main-effect associational model | **Feasible with restrictions** (13,123 complete cases) |
| C. S × D interaction | **Exploratory only** |
| C causal interpretation | **Not feasible** |
| D. Temporal holdout / LOLO / negative controls | **Feasible with restrictions** |
| D. Incremental predictive or causal claim | **Exploratory only / Not feasible** |
| Mahanadi-specific A/B/C inference | **Exploratory only** (31 D1 events; limited-AOI pilot) |

---

## 12. What Prompt 2 may implement if approved

Conditional on approval, Prompt 2 may implement:

1. **Experiment A2** (between-grid matched comparison) as the powered primary
   analysis, with A1 (within-grid self-match) as the high-priority restricted
   design.
2. **Experiment B1/B2** (recovery-time gap and discordance patterns) with
   explicit selection and multiplicity reporting.
3. **Experiment C main-effect association** with pre-event controls,
   cluster-robust inference and a leakage audit.
4. **Experiment D** temporal holdout, LOLO and negative controls.

Prompt 2 must not:

- implement or report a causal effect;
- use the composite `recovery_failure` as a primary binary outcome;
- use Stage 3 outcome-derived aggregates as clean controls;
- impute missing indicators, baselines or events;
- treat censored events as failures;
- make tipping/irreversibility/hysteresis claims from B3;
- change the primary exposure, outcome, caliper or split after seeing results;
- claim that six basins represent all of India or all semi-arid regions.

---

## 13. Reproducibility

All diagnostics are regenerated by:

```bash
.venv/bin/python results/research_extensions/recovery_memory/feasibility_diagnostics/compute_feasibility.py
```

The script reads only the immutable corrected outputs and writes only inside
`results/research_extensions/recovery_memory/feasibility_diagnostics/`.
`provenance_manifest.json` records SHA-256 hashes for every input and output,
the script hash, software versions and the no-imputation/no-modification
policies.

**Prompt 1 conclusion:** the extension is feasible as a restricted,
associational, multi-indicator study. The strongest design (within-grid
self-matching) is real but small; the powered design (between-grid matching) is
operationally ample but cannot control unmeasured stable geography. The
scientific return is highest for a carefully pre-specified, multi-indicator
analysis that separates completion, time-to-recovery, debt and discordance, and
that prohibits causal and tipping claims.
