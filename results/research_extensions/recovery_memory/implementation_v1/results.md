# Results — implementation v1

All numbers below are read from the generated tables in `tables/` and
`models/summary.json`. They are associational. Confidence intervals are 95%
unless stated. “Completion” means NDVI recovery within the six-month window;
non-completion includes administrative censoring at month 6.

## 1. Sample

| Quantity | Pooled |
|---|---:|
| Grid events reconstructed | 102,294 |
| Assessable events | 37,963 |
| Events with known prior state | 29,096 |
| **Eligible events** | **13,123** |
| **D1 (prior NDVI non-recovery)** | **2,103** |
| **D0 (prior NDVI recovery)** | **11,020** |
| Events with all three recovery times | 7,137 |
| NDVI recovered / censored at 6 months | 10,553 / 2,570 |

All seven feasibility reconciliation quantities match exactly
(`tables/feasibility_reconciliation.csv`): 13,123; 2,103; 11,020; 7,137;
102,294; 37,963; 29,096. Basin-level flow is in `tables/sample_flow.csv`; Mahanadi
contributes 454 eligible events (31 D1) and is a limited-AOI pilot.

## 2. Experiment A — matched twin droughts

### 2.1 Matching and reconciliation

| Set | Pairs | Unique exposed events | Unique exposed grids | Notes |
|---|---:|---:|---:|---|
| A1 within-grid | **363** | 363 | 358 | 370 D1 individually eligible; 376 is the feasibility grid upper bound |
| A2 between-grid | **2,031** | 2,031 | 1,822 | 72 unmatched: 7 no exact stratum, 65 caliper exhausted |
| A all-pairs preferred | **2,037** | 2,037 | — | within-grid pair when available, else between-grid |
| A2 0.50 SD caliper (sensitivity) | 2,059 | 2,059 | — | — |
| A2 1:3 with replacement (sensitivity) | 6,015 | 2,058 | — | repeated controls allowed |

The feasibility's 376 is not a pair count. It counts every D1 event in a grid
once the first D1 in that grid has a caliper candidate. The implementation
matches individual events: 370 D1 events are individually eligible and 363
within-grid pairs are formed. This is a documented reconciliation, not a
substituted design.

### 2.2 Balance

Between-grid matching is close to the 0.10 target: the largest pooled |SMD| after
matching is 0.079 (`gap_months`); the other covariates are ≤ 0.058.

Within-grid matching is **not balanced**. Pooled |SMD| after matching:

| Covariate | SMD after |
|---|---:|
| `stress_duration_months` | −0.170 |
| `gap_months` | −0.175 |
| `year` | −0.155 |
| `pre12_obs` | 0.099 |
| `S_z` | −0.004 |

The within-grid contrast therefore mixes prior state with event timing and
duration. It cannot be read as a clean within-grid effect.

### 2.3 Paired effects (pooled)

| Set | NDVI completion RD (95% CI) | p | Time-to-recovery OR (95% CI) |
|---|---|---:|---|
| A1 within-grid | **+0.223** (0.168, 0.283) | <0.001 | **1.998** (1.638, 2.436) |
| A2 between-grid | **−0.027** (−0.052, −0.002) | 0.036 | **0.877** (0.806, 0.955) |
| A all-pairs | **+0.003** (−0.022, 0.030) | 0.752 | 0.975 (0.896, 1.061) |
| A2 0.50 SD caliper | −0.026 (−0.052, 0.0005) | 0.056 | 0.877 (0.807, 0.954) |
| A2 1:3 replacement | −0.019 (−0.040, 0.001) | 0.066 | 0.904 (0.861, 0.949) |

The two primary designs disagree in sign. Within-grid, exposed events complete
more often (0.851 vs 0.628) and recover faster (OR 2.0); between-grid, exposed
events complete slightly less often (0.775 vs 0.802) and recover more slowly
(OR 0.88). The preferred all-pairs set, which is dominated by between-grid pairs,
is essentially null. This is a design-sensitivity finding, not a causal effect.

Secondary pooled outcomes (A all-pairs): LST completion +0.016 (−0.008, 0.041);
SM completion −0.002 (−0.023, 0.019); persistent-degradation SM +0.039 (0.015,
0.067); `max_srri` +0.028 (−0.001, 0.061); `mean_srri` +0.017 (−0.003, 0.038).
Within-grid `max_srri` is −0.074 (−0.151, −0.0001); between-grid +0.047 (0.018,
0.077). The indicator outcomes do not move together.

### 2.4 Basin differences (NDVI completion RD)

| Basin | Within-grid | Between-grid | All-pairs |
|---|---:|---:|---:|
| Godavari | +0.333 (0.111, 0.556) | −0.020 (−0.096, 0.060) | +0.028 (−0.048, 0.107) |
| Kaveri | +0.160 (0.069, 0.252) | −0.013 (−0.057, 0.030) | +0.004 (−0.042, 0.047) |
| Krishna | +0.183 (0.056, 0.310) | 0.000 (−0.059, 0.055) | +0.013 (−0.045, 0.070) |
| Narmada | +0.315 (0.164, 0.452) | −0.040 (−0.092, 0.016) | −0.002 (−0.056, 0.050) |
| Sabarmati | +0.250 (0.083, 0.417) | −0.075 (−0.136, 0.000) | −0.012 (−0.081, 0.066) |
| Mahanadi (pilot) | +0.333 (0.000, 1.000; n=3) | −0.280 (−0.480, −0.120; n=25) | −0.200 (−0.400, 0.000; n=25) |

Within-grid signs are positive in every basin, but the set is unbalanced and
small. Between-grid signs are near zero or negative. Mahanadi's between-grid
estimate is based on 25 pairs and is a pilot result, not a basin-wide effect.

Crude D1 vs D0 completion (no matching, from `tables/basin_atlas.csv`) ranges from
0.712 vs 0.740 (Godavari) and 0.818 vs 0.837 (Kaveri) to 0.581 vs 0.813
(Mahanadi pilot). These crude contrasts are not adjusted for severity or timing.

### 2.5 Exposure-definition sensitivity

Pooled crude NDVI risk differences (descriptive only): prior NDVI non-recovery
+3.29 pp (prevalence 16.0%); all-three non-recovery +2.41 pp (41.1%); none
recovered +5.04 pp (0.9%); persistent degradation −2.16 pp (84.6%); slow
recovery ≥4 months −0.67 pp (34.0%); prior SRRI above median +0.77 pp (50.0%).
The choice of exposure changes the sign in some definitions, so D should not be
treated as a general “recovery memory” variable.

## 3. Experiment B — decoupling of recovery times

Analysis set: 7,137 events with all three recovery times observed (selected on
all-three completion).

- Pooled gap: mean **1.907** months, median **2**, SD 1.317; support 0–4
  (0: 18.5%; 1: 21.8%; 2: 24.3%; 3: 21.0%; 4: 14.3%).
- Basin means: Narmada 2.08; Krishna 2.00; Mahanadi 1.94; Kaveri 1.89;
  Sabarmati 1.73; Godavari 1.70.
- P(gap ≥ 2): 0.598 (D1) vs 0.596 (D0); RD **+0.0017** (−0.0308, 0.0289).
- OLS gap model (pooled): D coefficient **−0.017** (−0.099, 0.066); S +0.092
  (0.059, 0.126); D×S −0.045 (−0.126, 0.035); R² = 0.013.
- Ordered logit (pooled): D log-odds −0.024, **OR 0.976** (0.874, 1.091);
  bootstrap 200 draws. OLS is the sensitivity.
- Patterns (share of eligible): all recovered 54.4%; none 2.7%; NDVI-only 2.6%;
  LST-only 2.6%; SM-only 5.5%; NDVI+LST 13.6%; NDVI+SM 9.8%; LST+SM 8.8%.
- Multinomial D odds ratios vs all-recovered: none 1.298 (1.003, 1.623);
  NDVI-only **0.593** (0.420, 0.783); LST-only **1.415** (1.144, 1.749);
  SM-only 0.980 (0.788, 1.165); NDVI+LST 0.819 (0.727, 0.951); NDVI+SM 0.937
  (0.791, 1.105); LST+SM 1.131 (0.961, 1.338).

Interpretation: the mean gap is about two months and is not shifted by D.
Pattern-specific associations exist (D1 is less likely to be NDVI-only or
NDVI+LST and more likely to be LST-only or none), but the pooled gap and ordered
model are near null. This is not evidence of a general decoupling mechanism.

## 4. Experiment C — compound recovery memory

Complete-case model n = 13,123 for D/S/outcome; 12,981 with full controls.
Pooled linear-probability estimates (cluster-robust by grid):

| Outcome | D estimate (95% CI) | S estimate (95% CI) | D×S (95% CI) |
|---|---:|---:|---:|
| NDVI completion | **−0.026** (−0.045, −0.008) | +0.001 (−0.008, 0.009) | −0.001 (−0.020, 0.019) |
| LST completion | +0.014 (−0.004, 0.032) | −0.007 (−0.015, 0.002) | +0.007 (−0.011, 0.025) |
| SM completion | +0.015 (−0.002, 0.033) | **−0.039** (−0.048, −0.030) | +0.016 (−0.002, 0.034) |
| `max_srri` (OLS) | +0.021 (−0.010, 0.052) | **+0.063** (0.048, 0.078) | −0.007 (−0.048, 0.033) |

Support: overlap coefficient **0.962** pooled, basin range **0.742–0.962**
(lowest Mahanadi); every basin has all five S-quintiles containing both D
levels. The spline sensitivity gives D = −0.023 (−0.042, −0.004); spline terms
are not individually interpreted.

Per-basin NDVI D estimates are all negative or null: Godavari −0.054 (−0.113,
0.005); Kaveri −0.027 (−0.059, 0.005); Krishna +0.0004 (−0.040, 0.041); Narmada
−0.033 (−0.069, 0.004); Sabarmati −0.054 (−0.110, 0.002); Mahanadi −0.160
(−0.288, −0.032). The Mahanadi interval is the only one excluding zero; it is a
pilot with 452 events.

Interaction (exploratory): pooled −0.001 (−0.020, 0.019); per basin Godavari
+0.051 (0.009, 0.093), Kaveri −0.025 (−0.059, 0.009), Krishna +0.020 (−0.024,
0.063), Narmada −0.019 (−0.062, 0.024), Sabarmati +0.051 (−0.009, 0.110),
Mahanadi −0.112 (−0.220, −0.005). Signs are inconsistent and intervals are wide.
The S × D surface marks 16 of 82 cells (all D=1) as unsupported; those cells are
not interpreted.

## 5. Experiment D — validation and leakage

### 5.1 Temporal holdout

Eligible period counts: ≤2012 6,827 / 6,296; ≤2010 5,672 / 7,451; ≤2014 8,168 /
4,955. After complete-case filtering for the model, the modelled counts are
6,801 / 6,180, 5,660 / 7,321, and 8,076 / 4,905 respectively.

| Split | NDVI AUC baseline → extended | ΔAUC (95% CI) | Split role |
|---|---|---:|---|
| ≤2010 | 0.512 → 0.526 | **+0.0136** (0.0102, 0.0170) | sensitivity |
| ≤2012 | 0.535 → 0.537 | +0.0020 (−0.0009, 0.0051) | primary |
| ≤2014 | 0.550 → 0.550 | −0.0002 (−0.0039, 0.0034) | sensitivity |

The incremental signal is **split-dependent**: positive for the earliest
training window, null for the primary and later window. This is not evidence of
a stable temporal memory. LST and SM deltas are near null or slightly negative
across splits; `max_srri` RMSE deltas are essentially zero.

### 5.2 Leave-one-basin-out

Pooled out-of-fold (n = 12,981): AUC 0.5946 → 0.5963, **ΔAUC +0.0016 (0.0006,
0.0029)**; Brier 0.1606 → 0.1603; calibration slope 0.387 → 0.395.

Per-basin NDVI ΔAUC: Sabarmati **+0.0080** (0.0012, 0.0160); Mahanadi
**+0.0063** (0.0008, 0.0121); Godavari +0.0022 (−0.0005, 0.0053); Narmada +0.0018
(−0.0021, 0.0057); Kaveri +0.0007 (−0.0015, 0.0029); Krishna −0.0025 (−0.0050,
0.0004). Only Sabarmati and the Mahanadi pilot exclude zero.

### 5.3 Negative controls and placebos

- Permutation of D within basin (200 permutations): observed ΔAUC 0.00197;
  permutation mean −0.00042, SD 0.00137; two-sided **p = 0.15**; observed
  percentile 0.96. The observed value is in the upper tail but not extreme.
- Future-event-severity placebo: ΔAUC **−0.0015** (baseline 0.497 → 0.496),
  n = 4,223. Near null, as required.
- Next-event-D leakage positive control: ΔAUC **+0.503** (baseline 0.497 →
  1.000), n = 4,223. Next D is exactly 1 − current NDVI recovery in
  4,252/4,252 cases. This confirms the leakage channel; it is not a placebo.
- Prior-two-event comparison: ΔAUC +0.0014, n = 4,205. Near null, weaker than
  the immediately prior state.

### 5.4 Leakage audit

`tables/leakage_audit.csv` records every predictor's source and availability.
D and `prior_max_srri` are measured before the current stress start; S is
measured during current stress before the recovery window; controls are measured
before the event. `max_srri`, recovery flags, current-event failure flags, and
Stage 3 outcome-derived aggregates are excluded from predictors. No outcome is
used to construct D, S, or any control.

## 6. Exploratory phase space

7,137 all-three events have real pre/post trajectories; 5,281 are gap-free
(consecutive observed months). Pooled descriptive geometry: mean return distance
0.970 (median 0.904); median loop area 7.94 z-units; 96.6% positive orientation;
median lag-0 correlation 0.581, lag-1 0.178, lag-2 −0.249, lag-3 −0.569. These
are noisy projections of three indicators. They do not identify hysteresis,
alternative stable states, tipping points, or irreversibility, and no such claim
is made.

## 7. Figures

| Figure | What it shows |
|---|---|
| `fig1_twin_event.png` | One real within-grid pair; title and `fig1_pair_used.csv` give the pair ID, both event IDs, grid ID, dates, D, and |ΔS|. |
| `fig2_within_grid.png` | Within-grid paired completion and matched differences. |
| `fig3_recovery_times.png` | Indicator-specific recovery-time distributions. |
| `fig4_decoupling.png` | Gap distribution and recovery-pattern shares. |
| `fig5_phase_space.png` | Exploratory NDVI–LST–SM geometry. |
| `fig6_compound_surface.png` | Descriptive S × D surface; unsupported cells marked. |
| `fig7_cross_basin.png` | Cross-basin forest of matched NDVI effects. |
| `fig8_inherited_state.png` | Recovered/unresolved/unknown composition by basin. |

## 8. Overall reading

- The sample is large, but the matched within-grid design is small and
  unbalanced; the between-grid design is better balanced but compares different
  grids. Their disagreement is the central result.
- Pooled completion differences are small: +0.3 pp (all-pairs), +22.3 pp
  (within-grid), −2.7 pp (between-grid).
- D is associated with a lower NDVI completion in the compound model (−2.6 pp)
  but not with the mean recovery-time gap, and the S × D interaction is ≈ 0.
- The predictive increment from D is small and split-dependent; the negative
  controls behave as expected except the structurally leaking next-D control.
- Basin heterogeneity and the Mahanadi pilot preclude a single basin ranking or
  a transfer claim.

## 9. Verification

- Focused extension tests: **15 passed**.
- Full repository test suite: **85 passed**.
- Feasibility reconciliation: 7/7 exact.
- Pipeline exit status 0; runtime 792.7 s.
- Manifests list every input/output with SHA-256 after the documentation is
  finalized.
