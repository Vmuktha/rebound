# Results — implementation v1.1 adjudication

This package is a read-only adjudication of two results in
`implementation_v1`. It does not re-run matching and does not modify v1.
Numbers below are read from the generated CSV/JSON files in this directory.
All estimates are associational. Confidence intervals are 95% unless stated.
The primary uncertainty interval is a percentile bootstrap that resamples
exposed grid clusters (2,000 draws, seed `20261211`). "Completion" means NDVI
recovery within the six-month window; non-completion includes administrative
censoring at month 6.

## 1. What was adjudicated

1. **A.** Why the within-grid matched contrast is **+0.223** while the
   between-grid matched contrast is **−0.027** and the preferred all-pairs
   contrast is **+0.003**. Specifically: is the positive within-grid result an
   artifact of measured covariate imbalance, does it survive a pre-specified
   adjustment ladder, and what estimand does it identify?
2. **B.** The eight-pattern multi-indicator recovery atlas and its
   basin-specific distribution, including recovery ordering among the 7,137
   events that recovered on all three indicators.

The exact 363 within-grid pairs are reconstructed from frozen v1 event records
and verified; they are unchanged (`within_grid_pair_verification.csv`, all 13
checks true).

## 2. The 363-pair reconstruction is exact

| Quantity | Value |
|---|---:|
| Within-grid pairs | **363** |
| Unique exposed events | 363 |
| Unique control events | 363 |
| Unique grids | **358** |
| Exposed D1 / control D0 | 363 / 363 |
| Exposed NDVI completion | **309** (0.8512) |
| Control NDVI completion | **228** (0.6281) |
| Discordant pairs | **141** |
| Exposed-only discordant | 111 |
| Control-only discordant | 30 |
| Unadjusted risk difference | **+0.2231404959** |

Every exposed and control event key exists in the frozen event history, the
outcome coding agrees with the event table on both sides, the same grid is on
both sides of every pair, and the prior recovery window ends before the current
stress start. The unadjusted RD reproduces v1 to 1e-12.

## 3. A — within-grid adjustment ladder

All four models use the same 363 pairs (726 events, 358 exposed grids, 141
discordant pairs). The outcome is NDVI completion. The D coefficient is a
within-pair risk difference from a linear probability model with pair fixed
effects. Intervals are exposed-grid percentile bootstrap intervals; the
two-way analytic interval is reported as a diagnostic because control grids
recur in the between-grid sets.

| Model | Covariates added | RD | 95% CI | p | Two-way analytic CI | Max abs SMD |
|---|---|---:|---:|---:|---:|---:|
| M0 | none (unadjusted) | **+0.2231** | 0.1621, 0.2841 | <0.001 | 0.1378, 0.3085 | 0.175 |
| M1 | duration, year, severity, season | **+0.2210** | 0.1602, 0.2808 | <0.001 | 0.1324, 0.3096 | 0.175 |
| M2 | M1 + inter-event gap | **+0.2245** | 0.1637, 0.2843 | <0.001 | 0.1361, 0.3128 | 0.175 |
| M3 | M2 + pre-event observation coverage | **+0.2232** | 0.1588, 0.2894 | <0.001 | 0.1352, 0.3112 | 0.175 |

M1 covariates are `stress_duration_months`, `year`, `S_z`, and `month_start`.
M2 adds `gap_months`. M3 adds `pre12_obs` only. Pre-event aligned indicator
means are deliberately not used because the 12-month pre-window can begin after
the preceding event and may lie on the inherited-state pathway.

The adjustment ladder does **not** attenuate the within-grid contrast. It stays
between +0.221 and +0.224 across M1–M3. The coefficient on `gap_months` is
essentially zero (+0.0006 in M2, +0.0010 in M3), and the other added covariates
are imprecise. Model conditioning is high (condition number 2,640 in M1 and
about 95,000 in M2–M3), so the covariate coefficients are not interpreted.

### 3.1 Conditional-logit odds ratios (secondary)

These odds ratios condition on the 141 discordant pairs only. They are not
odds ratios of cumulative recovery and are not directly comparable to the
marginal RDs.

| Model | Conditional OR | 95% bootstrap CI |
|---|---:|---:|
| M0 | 3.700 | 2.525, 5.762 |
| M1 | 4.698 | 2.999, 11.535 |
| M2 | 5.336 | 3.198, 16.383 |
| M3 | 5.236 | 3.229, 17.097 |

The direction agrees with the RD, but the conditional OR is unstable as
covariates are added because only 141 pairs carry outcome discordance.

### 3.2 Remaining imbalance

Within-grid matching is **not balanced**. Pooled standardized mean differences
(exposed − control) in the 363-pair sample:

| Covariate | SMD |
|---|---:|
| `gap_months` | **−0.175** |
| `stress_duration_months` | **−0.170** |
| `year` | **−0.155** |
| `pre12_obs` | +0.099 |
| `S_z` | −0.004 |
| `month_start` | −0.003 |
| `lat`, `lon` | 0.000 (same grid) |

Exposed events have shorter stress duration, a shorter inter-event gap, and
occur slightly earlier. Regression adjustment changes the D estimate only
slightly; it does not make the matched sample balanced and does not remove
unmeasured time-varying confounding. The maximum absolute SMD is 0.175, above
the 0.10 target used for the between-grid set.

### 3.3 A4 adjudication

The +0.223 result **remains positive and does not attenuate** under the
pre-specified measured-covariate adjustment ladder. It is also not explained by
`gap_months`: adding gap changes the estimate by less than 0.004. The result is
therefore not a simple duration, timing, or gap artifact in the measured data.

It is nevertheless **not a causal effect** and should not be described as one:

- the matched sample is unbalanced on duration, gap, year, and coverage;
- the within-grid design is restricted to grids that contain both D levels and
  can be matched, so it is a selected subset of eligible events;
- unmeasured, time-varying grid conditions (management, irrigation, land use,
  disturbance, sensor/retrieval conditions) can differ between the two events
  and are not absorbed by the pair fixed effect;
- the between-grid and all-pairs designs answer different questions and give
  near-null or slightly negative contrasts;
- `gap_months` is plausibly on the event-timing/inherited-state pathway, so M2
  is a different estimand (a more direct contrast), not a cleaner confounder
  adjustment.

The defensible statement is: **among same-grid matched event pairs, prior NDVI
non-recovery is associated with about 22 percentage points higher subsequent
NDVI completion, and this association is robust to the measured adjustment
ladder but remains vulnerable to unmeasured time-varying confounding and the
selected pair sample.**

### 3.4 Sensitivity sets are between-grid, not within-grid

v1 contains no within-grid 0.50 SD caliper or 1:3 replacement pair file. The
two available sensitivity sets are **between-grid** redesigns and are labelled
as such. They are not substitutes for the within-grid analysis and should not
be compared to +0.223 as if they were the same estimand.

| Set | Pairs | Events | RD | 95% CI | p | Max abs SMD |
|---|---:|---:|---:|---:|---:|---:|
| Between-grid primary | 2,031 | 4,062 | −0.0266 | −0.0497, −0.0005 | 0.050 | 0.079 |
| Between-grid, 0.50 SD caliper | 2,059 | 4,118 | −0.0262 | −0.0523, −0.0029 | 0.027 | 0.077 |
| Between-grid, 1:3 replacement | 6,015 | 12,030 | −0.0191 | −0.0399, 0.0008 | 0.063 | 0.089 |

## 4. C — spatial versus longitudinal decomposition

The six-row documented comparison is in
`spatial_longitudinal_decomposition.csv`. The naive pooled row is unmatched;
the other rows are matched and/or adjusted. The designs are not interchangeable
estimands.

| Comparison | Pairs | Events | Grids | RD | 95% CI | Max abs SMD |
|---|---:|---:|---:|---:|---:|---:|
| Naive pooled D1 vs D0 | 0 | 13,123 | 7,531 | **−0.0329** | −0.0532, −0.0135 | 0.100 |
| Between-grid matched, unadjusted | 2,031 | 4,062 | 1,822 | **−0.0266** | −0.0497, −0.0005 | 0.079 |
| Within-grid matched, unadjusted | 363 | 726 | 358 | **+0.2231** | 0.1621, 0.2841 | 0.175 |
| Within-grid adjusted, M1 | 363 | 726 | 358 | **+0.2210** | 0.1602, 0.2808 | 0.175 |
| Within-grid adjusted, M2 | 363 | 726 | 358 | **+0.2245** | 0.1637, 0.2843 | 0.175 |
| Preferred all-pairs, unadjusted | 2,037 | 4,074 | 1,826 | **+0.0034** | −0.0221, 0.0290 | 0.054 |

The spread across rows is a **design/estimand difference**, not evidence of a
single homogeneous effect. The naive pooled contrast mixes D1 and D0 events
across grids and is confounded by location and event composition. The
between-grid contrast compares different locations in the same basin and is
near null/slightly negative. The within-grid contrast compares two events in
the same location and is strongly positive, but in a selected, unbalanced
sample. The preferred all-pairs set contains 363 within-grid pairs and 1,674
between-grid pairs, so it is dominated by between-grid pairs and is therefore
close to the between-grid result.

This table does **not** establish spatial heterogeneity, a Simpson's-paradox
mechanism, or a causal within-grid effect. It shows that the reported sign
depends on the design and estimand. A formal test of spatial effect
modification was not pre-specified and is not claimed.

## 5. B — eight-pattern recovery atlas

### 5.1 Denominator and reconciliation

The eight patterns are mutually exclusive and are defined on **all 13,123
eligible events** for which the three recovery flags are observed. The counts
sum exactly to 13,123 and reproduce v1 (`pattern_count_reconciliation.csv`).

The **7,137** events with complete recovery times for all three indicators are
exactly the `all_recovered` pattern. They are **not** an alternative
eight-pattern denominator: within the 7,137, every event recovered on NDVI,
LST, and SM, so a pattern breakdown would have one non-empty category. The
informative decomposition of the 7,137 is therefore the recovery-ordering
analysis in section 5.4, not an invented eight-way split.

Indicator-specific missingness/eligibility:

| Indicator | Recovered | Censored at 6 months | Recovery time observed |
|---|---:|---:|---:|
| NDVI | 10,553 | 2,570 | 10,553 |
| LST | 10,418 | 2,705 | 10,418 |
| SM | 10,297 | 2,826 | 10,297 |
| All three recovered | **7,137** | — | 7,137 |

Recovery flags are observed for all 13,123 eligible events; recovery times are
observed only when the indicator recovered. Censoring is retained as
censoring, not coded as failure or as a late recovery.

### 5.2 Pattern counts, shares, and D association

Pattern labels are operational descriptions of the three binary recovery
outcomes. They do not identify a mechanism.

| Pattern | n | Share of 13,123 | 95% CI | D1 | D0 | RD (D1−D0) | 95% CI | RRR vs all-recovered | 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All three recovered | **7,137** | **54.4%** | 53.6, 55.2 | 1,188 | 5,949 | **+0.0251** | 0.0025, 0.0468 | 1.000 | — |
| No indicator recovered | 349 | 2.7% | 2.4, 2.9 | 67 | 282 | +0.0063 | −0.0015, 0.0144 | 1.190 | 0.900, 1.530 |
| NDVI only | 346 | 2.6% | 2.4, 2.9 | 32 | 314 | **−0.0133** | −0.0190, −0.0070 | **0.510** | 0.337, 0.714 |
| LST only | 345 | 2.6% | 2.4, 2.9 | 71 | 274 | **+0.0089** | 0.0008, 0.0176 | **1.298** | 0.972, 1.688 |
| SM only | 726 | 5.5% | 5.1, 5.9 | 122 | 604 | +0.0032 | −0.0072, 0.0147 | 1.011 | 0.821, 1.243 |
| NDVI + LST | 1,786 | 13.6% | 13.1, 14.2 | 220 | 1,566 | **−0.0375** | −0.0515, −0.0229 | **0.703** | 0.602, 0.814 |
| NDVI + SM | 1,284 | 9.8% | 9.3, 10.3 | 193 | 1,091 | −0.0072 | −0.0203, 0.0064 | 0.886 | 0.754, 1.040 |
| LST + SM | 1,150 | 8.8% | 8.3, 9.2 | 210 | 940 | **+0.0146** | 0.0005, 0.0281 | 1.119 | 0.943, 1.307 |

The largest pattern is all-three recovery (54.4%). The next largest are
NDVI+LST (13.6%), NDVI+SM (9.8%), and LST+SM (8.8%). Single-indicator recovery
is uncommon (2.6–5.5%). Prior NDVI non-recovery (D1) is associated with lower
NDVI-only and NDVI+LST shares and a higher LST-only share; this is an
association among outcomes, not evidence that NDVI recovery suppresses or
causes thermal recovery.

Median recovery month among recovered events, by pattern (recovery times are
integer months 2–6; censored indicators have no time):

| Pattern | NDVI | LST | SM |
|---|---:|---:|---:|
| All three recovered | 2 | 3 | 2 |
| No indicator recovered | — | — | — |
| NDVI only | 2 | — | — |
| LST only | — | 3 | — |
| SM only | — | — | 4 |
| NDVI + LST | 2 | 2 | — |
| NDVI + SM | 2 | — | 2 |
| LST + SM | — | 3 | 3 |

The full per-pattern counts, means, medians, and censored counts are in
`recovery_ordering_patterns.csv`.

### 5.3 Multinomial D association with grid-clustered uncertainty

The multinomial logit uses all 13,123 events, reference = all three recovered,
and adjusts for S, D×S, and basin fixed effects. Standard errors are analytic
grid-clustered. ORs are identified contrasts relative to the reference class.

| Pattern vs all recovered | OR | 95% CI |
|---|---:|---:|
| No indicator recovered | 1.201 | 0.908, 1.589 |
| NDVI only | **0.558** | 0.383, 0.814 |
| LST only | 1.314 | 0.997, 1.732 |
| SM only | 0.909 | 0.737, 1.122 |
| NDVI + LST | **0.756** | 0.648, 0.882 |
| NDVI + SM | 0.865 | 0.731, 1.024 |
| LST + SM | 1.051 | 0.893, 1.236 |

The clearest associations are lower odds of NDVI-only and NDVI+LST patterns
(and a correspondingly higher relative share of all-three recovery) among D1
events. The LST-only OR is above 1 but its interval includes 1. These are
descriptive contrasts; they do not identify a causal pathway.

**Reconciliation with v1.** v1 reported exponentiated multinomial class
coefficients from a non-identified `sklearn` parameterisation. The identified
reference-class contrasts recomputed here differ by a roughly constant
multiplicative factor of about 1.06–1.08; signs and qualitative conclusions are
unchanged (`v1_multinomial_reconciliation.csv`). v1 is not modified.

### 5.4 Basin-specific pattern distribution

Rows sum to 100% within each basin. Full counts, shares, CIs, D RDs, RRRs, and
recovery times for all 56 basin–pattern rows are in
`basin_pattern_distribution.csv`.

| Basin | Eligible | D1 | All recovered | None | NDVI only | NDVI+LST | LST+SM | All-recovered D RD (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Godavari | 1,400 | 274 | 57.1% | 2.8% | 1.5% | 7.9% | 12.2% | +0.044 (−0.021, 0.111) |
| Kaveri | 4,686 | 688 | 55.7% | 1.6% | 2.9% | 17.0% | 8.0% | −0.002 (−0.041, 0.036) |
| Krishna | 2,518 | 401 | 52.8% | 2.3% | 1.2% | 15.5% | 8.9% | +0.007 (−0.048, 0.060) |
| Narmada | 2,621 | 540 | 51.3% | 4.2% | 1.9% | 7.3% | 11.2% | **+0.077** (0.031, 0.122) |
| Sabarmati | 1,444 | 169 | 58.4% | 0.3% | 6.0% | 14.6% | 5.3% | +0.068 (−0.006, 0.145) |
| Mahanadi (pilot) | 454 | 31 | **46.3%** | **14.3%** | 5.7% | 19.2% | 2.0% | **−0.254** (−0.406, −0.091) |
| **Pooled** | **13,123** | **2,103** | **54.4%** | **2.7%** | **2.6%** | **13.6%** | **8.8%** | **+0.025** (0.002, 0.047) |

Basin distributions are visibly different: Kaveri has the highest NDVI+LST
share (17.0%), Sabarmati the highest NDVI-only share (6.0%), and Mahanadi the
highest none-recovered share (14.3%). Mahanadi is a **1,102-grid limited-AOI
pilot** with only 31 D1 events; its all-recovered D RD (−0.254) is based on 7
D1 events and is not a geographic validation of the other basins. No basin
ranking or transfer claim is made.

### 5.5 Recovery ordering among the 7,137 all-three events

Among all-three-recovered events, the ordering of first recovery months is
defined from integer recovery times 2–6. There are 13 exhaustive categories:
6 strict permutations, 6 pair-tie positions, and all-equal. Counts sum to
7,137 in every basin and pooled (`ordering_count_reconciliation.csv`).

| Ordering | n | Share of 7,137 | 95% CI |
|---|---:|---:|---:|
| All three same month | 1,323 | 18.5% | 17.6, 19.4% |
| NDVI = SM < LST | 1,116 | 15.6% | 14.8, 16.5% |
| NDVI = LST < SM | 1,000 | 14.0% | 13.2, 14.8% |
| LST = SM < NDVI | 702 | 9.8% | 9.2, 10.5% |
| SM < NDVI = LST | 515 | 7.2% | 6.6, 7.9% |
| SM < LST < NDVI | 421 | 5.9% | 5.4, 6.5% |
| NDVI < SM < LST | 380 | 5.3% | 4.8, 5.9% |
| SM < NDVI < LST | 349 | 4.9% | 4.4, 5.4% |
| NDVI < LST < SM | 342 | 4.8% | 4.3, 5.3% |
| NDVI < LST = SM | 300 | 4.2% | 3.7, 4.7% |
| LST < NDVI = SM | 236 | 3.3% | 2.9, 3.7% |
| LST < NDVI < SM | 235 | 3.3% | 2.9, 3.7% |
| LST < SM < NDVI | 218 | 3.1% | 2.6, 3.5% |

Compact summaries (`all_three_ordering_summary.csv`):

- NDVI strictly earlier than both LST and SM: **722 (10.1%)**.
- NDVI tied for earliest with LST or SM: **2,116 (29.6%)**.
- NDVI earlier than or tied with SM: **3,374 (47.3%)**.
- SM strictly later than both NDVI and LST: **577 (8.1%)**.
- At least one tie: **5,192 (72.7%)**.

Indicator median recovery months among recovered all-three events are NDVI 2,
LST 3, and SM 2. The ordering is descriptive; ties are common and no mechanism
is inferred.

## 6. What the results do and do not support

Supported:

- The 363 within-grid pairs are reproduced exactly.
- The within-grid +0.223 association is not attenuated by the measured M1–M3
  adjustment ladder.
- The between-grid and all-pairs contrasts are near null or slightly negative.
- The eight patterns sum to 13,123; all-three recovery is the largest pattern
  (7,137, 54.4%); basin distributions differ descriptively.
- Among all-three events, NDVI is often the earliest or tied-earliest
  indicator, but ties are common.

Not supported:

- A causal effect of prior NDVI non-recovery on recovery.
- A claim that the within-grid and between-grid results estimate the same
  quantity.
- A claim of spatial heterogeneity, a Simpson's-paradox mechanism, or a basin
  ranking.
- A claim about subsoil moisture, irrigation, land management, or "false
  canopy recovery". The operational pattern is discordance among indicators,
  not evidence of a hidden mechanism.
- A claim that the +0.223 result is clean within-grid evidence; balance fails
  and unmeasured time-varying confounding remains.
