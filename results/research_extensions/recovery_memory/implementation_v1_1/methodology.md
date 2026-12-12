# Methodology — implementation v1.1 adjudication

This document records how the v1.1 adjudication was computed. It is a
read-only extension of `implementation_v1`; v1 is treated as frozen and
immutable. The authoritative design specification remains
`../analysis_specification.md`. Where v1.1 adds a new descriptive analysis, the
addition is labelled and its estimand is stated.

## 1. Scope, inputs, and immutability

- Repository: `rebound-public`.
- Parent: `results/research_extensions/recovery_memory/implementation_v1/`.
- Output root: `results/research_extensions/recovery_memory/implementation_v1_1/`.
- Code: `rebound/research_extensions/recovery_memory/adjudication/`.
- No file under `implementation_v1/`, the corrected Layer 0/1 outputs, the
  original data, `_superseded/`, or protected repositories is written by this
  pipeline.
- No matching is re-run. The v1 pair file is the authoritative pair identity.

Before modelling, `data.verify_immutable_v1()` verifies every SHA-256 hash in
the v1 manifest. The pipeline aborts if any v1 output is missing or changed.
The same verification runs after all outputs are written, and
`models/summary.json` records the result. The final run verified **53/53 v1
outputs with zero mismatches** before and after.

Inputs read:

- `implementation_v1/datasets/event_history.parquet`
- `implementation_v1/datasets/matched_pairs.parquet`
- `implementation_v1/datasets/recovery_outcomes.parquet`
- `implementation_v1/tables/experiment_a_effects.csv`
- `implementation_v1/tables/experiment_a_balance.csv`
- `implementation_v1/tables/experiment_a_matching_counts.csv`
- `implementation_v1/tables/experiment_b_patterns.csv`
- `implementation_v1/models/summary.json`
- feasibility `analysis_specification.md`, `sample_size_and_coverage.csv`,
  `feasibility_report.md`
- the adjudication source files themselves

## 2. Identifier and outcome conventions

`grid_id` is not globally unique. Throughout, `grid_key = basin|grid_id` and
`event_key = grid_key|event_id`. Pairs are keyed by `pair_id`, and the same
physical grid must appear on both sides of a within-grid pair.

- Primary exposure `D`: 1 if the preceding NDVI event did not achieve recovery,
  0 if it did, missing if the inherited state is unknown. D is measured before
  the current stress start.
- Primary outcome: `recovery_achieved_ndvi`, a binary indicator of NDVI
  recovery within the six-month window.
- Recovery time: first month with recovery, integer 2–6. An event that does not
  recover within the window is administratively censored at month 6; censoring
  is not failure and is not silently recoded as recovery.
- `all3_rec_time == 1` means all three indicator recovery times are observed.
  This is exactly the `all_recovered` pattern.

## 3. A1 — exact reconstruction of the 363 pairs

`data.within_pairs()` selects `set == "A1_within_primary"` from the frozen v1
pair file. It aborts unless there are exactly 363 pairs, and it checks:

- 363 unique pair IDs;
- 363 unique exposed event keys and 363 unique control event keys;
- exposed and control are on the same `grid_key` and same `grid_id`, in the
  same basin, and are different events;
- every exposed event has D=1 and every control has D=0;
- the primary outcome is complete on both sides;
- each event's prior recovery window ends strictly before its current stress
  start;
- every event key exists in the frozen event history.

`analysis_a.verify_pairs()` then verifies the reported pair counts, the 309/228
completion split, the 141 discordant pairs (111 exposed-only, 30 control-only),
and the unadjusted RD. The RD is the mean of the 363 within-pair differences:

\[
\widehat{RD}_{unadj} = \frac{1}{363}\sum_{p=1}^{363}(Y_{p,1}-Y_{p,0})
= 0.2231404959.
\]

This equals the v1 within-grid effect to 1e-12. Pair identities and outcomes
are therefore reproduced, not re-derived by a new matching algorithm.

## 4. A2 — nested pair fixed-effects adjustment

### 4.1 Estimator

The primary adjusted estimand is a within-pair risk difference from a linear
probability model (LPM) with a fixed effect for each pair:

\[
Y_{pi} = \alpha_p + \beta D_{pi} + X_{pi}'\gamma + \varepsilon_{pi},
\]

where \(p\) indexes the 363 pairs and \(i\in\{0,1\}\) indexes the control and
exposed event. The pair fixed effect absorbs all grid-invariant confounders,
including latitude and longitude. The model is fitted by within-pair demeaning
(`models.pair_fe_lpm`), so the reported \(\beta\) is the adjusted within-pair
contrast.

The LPM is used deliberately: the coefficient is directly the risk difference
on the percentage-point scale requested by the adjudication, and pair fixed
effects are simple to absorb. It is a linear probability model, not a logit;
predictions are not constrained to [0,1]. The conditional logit in section 4.4
is a secondary check.

### 4.2 Model ladder

The four models are frozen in `adjudication/config.py`:

| Model | Covariates |
|---|---|
| M0 | none (unadjusted) |
| M1 | `stress_duration_months`, `year`, `S_z`, `month_start` |
| M2 | M1 + `gap_months` |
| M3 | M2 + `pre12_obs` |

Rationale and limits:

- M1 contains the current-event duration, calendar year, current-event severity
  (`S_z`, basin-standardised maximum CSI during the current stress months), and
  season (`month_start`). These are measured before or during the current
  stress episode and before the recovery window.
- M2 adds the inter-event gap. Gap is plausibly on the event-timing/inherited-
  state pathway, so M2 is a **different estimand** (a more direct contrast),
  not a cleaner confounder adjustment. It is reported with that caveat.
- M3 adds `pre12_obs`, the count of observed pre-event months in the 12-month
  window. It is the only additional pre-specified covariate added.
- Pre-event aligned indicator means (`pre_ndvi_aligned`, `pre_lst_aligned`,
  `pre_sm_aligned`) are **not** used. The 12-month pre-window can begin after
  the preceding event and can therefore lie on the inherited-state pathway.
  Adjusting for them would risk conditioning on a consequence of D.
- No outcome-derived variable is used as a predictor.

### 4.3 Uncertainty and clustering

The primary interval is a percentile bootstrap that resamples **exposed grid
clusters** with replacement, 2,000 draws, seed `20261211`. Pairs are retained
with their grid; the within-pair contrast is recomputed in each draw. This
accounts for repeated events within a grid and for the fact that the same
physical grid can contribute more than one pair.

Two analytic diagnostics are also reported:

- a one-way cluster-robust sandwich covariance clustered by exposed grid;
- a two-way sandwich covariance clustered by exposed grid and control grid,
  with the pair intersection subtracted.

Two-way clustering matters for the between-grid and all-pairs sets because
control grids recur (194 of 2,031 primary between-grid pairs). Within-grid
pairs use the same grid on both sides; for those pairs the two-way calculation
collapses to the one-way calculation, which is why the one-way and two-way
columns are identical in the within-grid tables.

The analytic covariance uses a finite-sample correction
\((G/(G-1))((n-1)/(n-k-\text{absorbed pairs}))\) and a pseudo-inverse for
numerical stability. Bootstrap p-values are two-sided percentile summaries and
are descriptive; no multiplicity correction is applied.

### 4.4 Conditional logit (secondary)

`models.conditional_logit()` fits a fixed-effects logit on the 141 discordant
pairs by conditioning on the pair. It uses the case-minus-noncase covariate
difference and a Newton update. The resulting odds ratio is conditional on
discordant pairs and is not an odds ratio of cumulative recovery. It is
reported as a secondary check because it discards the 222 concordant pairs and
becomes unstable as covariates are added.

The v1 time-to-recovery result is separately reproduced by
`analysis_a.time_to_recovery_verification()`: a discrete-time hazard odds ratio
for months 2–6 with month dummies and pair-clustered covariance. The v1 value
1.9976 (1.6379, 2.4363) is reproduced exactly. This is a per-month hazard odds
ratio, not an odds ratio of cumulative recovery; non-recovery is censored at
month 6.

### 4.5 Balance

Balance is recomputed from the frozen event records on unique matched events,
not by averaging pair rows. For each covariate, the standardized mean difference
is

\[
SMD = \frac{\bar{x}_{D=1}-\bar{x}_{D=0}}
{\sqrt{(s_1^2+s_0^2)/2}}.
\]

The within-grid matched sample is not balanced: the largest absolute SMD is
0.175 (`gap_months`), followed by 0.170 (`stress_duration_months`) and 0.155
(`year`). Regression adjustment changes the D estimate only slightly; it does
not rebalance the sample. `max_abs_smd_matched_sample` is therefore reported
unchanged across M0–M3, with an explicit note.

`analysis_a.covariate_overlap()` additionally reports within-pair differences,
their standard deviations, and the percentage of pairs with a nonzero
difference. This documents how much identifying variation remains after the
pair fixed effect.

### 4.6 Sensitivity sets

v1 contains two between-grid sensitivity sets:

- `A2_sens_caliper_0.50`: same-basin different-grid matching with a wider
  0.50 SD severity caliper;
- `A2_sens_1to3_replacement`: same-basin different-grid matching with 1:3
  controls and replacement.

Neither is a within-grid sensitivity set, because no within-grid 0.50 SD or 1:3
pair file exists in v1. They are run through the same M0–M3 ladder but are
labelled **between-grid** and are not compared to the within-grid estimate as
if they shared an estimand.

## 5. B — eight-pattern atlas

### 5.1 Pattern definition

`analysis_b.pattern_frame()` starts from `eligible == 1` events and reads the
three binary recovery flags. It maps them to eight mutually exclusive patterns:

| Pattern | NDVI | LST | SM |
|---|---:|---:|---:|
| `all_recovered` | 1 | 1 | 1 |
| `none_recovered` | 0 | 0 | 0 |
| `ndvi_only` | 1 | 0 | 0 |
| `lst_only` | 0 | 1 | 0 |
| `sm_only` | 0 | 0 | 1 |
| `ndvi_lst` | 1 | 1 | 0 |
| `ndvi_sm` | 1 | 0 | 1 |
| `lst_sm` | 0 | 1 | 1 |

A missing flag would raise an error rather than be imputed. All 13,123 eligible
events have all three flags observed, so the eight counts sum to 13,123.

The **7,137** events with `all3_rec_time == 1` are exactly the `all_recovered`
pattern. They are not a separate eight-pattern denominator. A breakdown of the
7,137 by the same eight patterns would have one non-empty category. To avoid
inventing a pattern split, v1.1 reports the 7,137 as the all-recovered pattern
and analyses their indicator **ordering** separately.

### 5.2 Shares, D differences, and uncertainty

For each pattern \(k\):

\[
\text{share}_k = n_k / 13{,}123,
\qquad
RD_k = \hat{P}(k\mid D=1) - \hat{P}(k\mid D=0),
\]

\[
RRR_k = \frac{\hat{P}(k\mid D=1)/\hat{P}(\text{all}\mid D=1)}
{\hat{P}(k\mid D=0)/\hat{P}(\text{all}\mid D=0)}.
\]

Confidence intervals for shares, D differences, and RRRs use a grid-cluster
percentile bootstrap (2,000 draws), resampling grids and retaining all events
in a selected grid. Pattern counts are observed counts; the intervals describe
sampling variability of percentages, not uncertainty in the count itself.

### 5.3 Multinomial association

`models.multinomial_logit_cluster()` fits a multinomial logit over the eight
patterns with reference `all_recovered`, predictors `D`, `S_z`, `D×S_z`, and
basin fixed effects. It uses L-BFGS-B on the negative log-likelihood and an
analytic grid-clustered sandwich covariance.

The coefficient for each non-reference class is identified relative to the
reference class. The reported OR is \(\exp(\beta_k - \beta_{\text{ref}})\), with
\(\beta_{\text{ref}}\equiv 0\). This is the identified contrast. The v1 table
reported exponentiated raw `sklearn` class coefficients from a
non-identified parameterisation; those are not the same quantity. The v1.1
reconciliation table reports both and the ratio; v1 is not changed.

### 5.4 All-three recovery ordering

`analysis_b.all_three_ordering()` takes the 7,137 `all3_rec_time == 1` events
and compares the three integer recovery times. It enumerates 13 exhaustive
categories:

- 6 strict permutations (`NDVI < LST < SM`, etc.);
- 6 pair-tie positions (`NDVI = LST < SM`, etc.);
- `all_equal` (all three in the same month).

Counts are checked to sum to 7,137 in every basin and pooled. Shares and D
differences use the same grid-cluster bootstrap. The compact summaries
(`all_three_ordering_summary.csv`) aggregate exhaustive categories without
double counting; overlapping summaries are labelled as overlapping.

## 6. C — spatial versus longitudinal decomposition

`analysis_c.decomposition()` writes six documented rows:

1. naive pooled D1 vs D0 (unmatched, all 13,123 eligible events);
2. between-grid matched, unadjusted;
3. within-grid matched, unadjusted;
4. within-grid adjusted, M1;
5. within-grid adjusted, M2;
6. preferred all-pairs, unadjusted.

Each row carries its own estimand, sample size, pair count, unique-grid count,
covariates, matched-sample balance, effect, interval, p-value, and limitation
text. The table is a **design decomposition**, not a single model. It documents
that the rows answer different questions:

- naive pooled: unadjusted mix of all D1/D0 events across locations;
- between-grid: same-basin different-location twin droughts;
- within-grid: same-location twin droughts, selected to grids with both D
  levels and a caliper match;
- all-pairs: one pair per exposed event; 363 within-grid and 1,674 between-grid
  pairs, so it is dominated by between-grid pairs.

No formal spatial effect-modification test is claimed.

## 7. Reproducibility and implementation notes

- Seeds: `SEED = 20261211`; `BOOTSTRAP = 2000`.
- Runtime of the final pipeline: about 77 seconds on the development machine.
- The environment does not have `statsmodels` or `lifelines`. The pair-FE LPM,
  conditional logit, multinomial logit, cluster sandwich covariance, and
  bootstrap are implemented with `numpy`, `pandas`, and `scipy.optimize`.
  These substitutions are documented rather than hidden.
- All models use complete cases on their own variables. Row exclusions are
  counted in `missing_rows_excluded`; no row is silently dropped and no value
  is imputed.
- The pipeline writes `models/summary.json`, all required CSV tables, three
  analysis datasets, five figures, `provenance_manifest.json`, and
  `sha256_manifest.json`.
- The manifests are regenerated after documentation is written, so the
  documentation files are hashed alongside the tables and figures.

## 8. Validation performed

The pipeline and tests check:

- v1 immutability (53/53 SHA-256 hashes, before and after);
- exact 363 pair identities, unique events, unique grids, D coding, and outcome
  coding against `event_history.parquet`;
- exact reproduction of the v1 unadjusted RD and completion counts;
- exact reproduction of v1 balance SMDs for all frozen sets;
- exact reproduction of the v1 time-to-recovery hazard OR and CI;
- pattern counts summing to 13,123 and matching v1 (`pattern_count_reconciliation.csv`);
- basin pattern shares summing to each basin's denominator;
- ordering counts summing to 7,137 and 13 categories;
- model reproducibility (M0 point estimate and bootstrap interval; M1 point
  estimate);
- cluster handling (358 exposed-grid clusters; 2,000 bootstrap draws; two-way
  analytic intervals where grid roles differ).

The focused test module is `tests/test_recovery_memory_adjudication.py`.

## 9. Deliberate non-claims

The v1.1 package does not claim:

- a causal effect of inherited NDVI state;
- that the within-grid and between-grid estimates identify the same estimand;
- spatial heterogeneity, a Simpson's-paradox mechanism, or a basin ranking;
- a subsoil-moisture, irrigation, management, or "false canopy recovery"
  mechanism;
- that the eight pattern labels are mechanistic categories rather than
  operational descriptions of three binary outcomes.
