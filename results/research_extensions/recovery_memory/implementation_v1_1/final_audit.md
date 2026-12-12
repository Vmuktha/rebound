# Final audit — implementation v1.1 adjudication

Date: 2026-12-11. Repository: `rebound-public`. No commit, push, or publication
was made. `implementation_v1` and all corrected Layer 0/1, Stage 3/4/5, original
data, and `_superseded/` files are unchanged.

## 1. Required deliverable checklist

| Requirement | Status | Evidence |
|---|---|---|
| `results.md` | Present | Exact A/B/C estimates, counts, CIs |
| `methodology.md` | Present | Design, estimators, estimands, deviations |
| `within_grid_adjustment.csv` | Present | M0–M3, 363 pairs |
| `recovery_ordering_patterns.csv` | Present | Eight patterns, 13,123 denominator |
| `basin_pattern_distribution.csv` | Present | 56 basin–pattern rows |
| `spatial_longitudinal_decomposition.csv` | Present | Six documented rows |
| Four publication-quality figures | Present | `figures/fig1`–`fig4` (plus `fig5`) |
| `limitations_and_interpretation.md` | Present | 31 numbered limitations |
| `provenance_manifest.json` | Present | 24 inputs, all outputs |
| `sha256_manifest.json` | Present | Inputs and outputs hashed |
| `final_audit.md` | This file | — |
| Tests | Present | `tests/test_recovery_memory_adjudication.py` |
| Rerunnable pipeline | Present | `rebound/.../adjudication/pipeline.py` |

## 2. Immutability of implementation_v1

`data.verify_immutable_v1()` verifies every hash in the v1
`sha256_manifest.json` before and after the v1.1 pipeline:

- v1 outputs recorded: **53**
- missing: **0**
- SHA-256 mismatches: **0**
- result: **immutable = true**

The v1.1 pipeline reads v1 datasets/tables/models and writes only under
`results/research_extensions/recovery_memory/implementation_v1_1/`. It does not
re-run matching and does not write to v1.

## 3. Exact 363-pair verification

`within_grid_pair_verification.csv` has 13 rows, all `match = true`:

| Check | Expected | Observed |
|---|---:|---:|
| Pair count | 363 | 363 |
| Unique pair IDs | 363 | 363 |
| Unique exposed events | 363 | 363 |
| Unique control events | 363 | 363 |
| Unique grids | 358 | 358 |
| Exposed NDVI completion | 309 | 309 |
| Control NDVI completion | 228 | 228 |
| Discordant pairs | 141 | 141 |
| Exposed-only discordant | 111 | 111 |
| Control-only discordant | 30 | 30 |
| Unadjusted RD | 0.2231404958677686 | 0.2231404958677686 |
| Exposed outcome matches event history | true | true |
| Control outcome matches event history | true | true |

Additional checks: every exposed event has D=1, every control has D=0, both
sides are on the same `grid_key` and `grid_id`, the events differ, the basin
matches, the primary outcome is complete, and the prior recovery window ends
strictly before the current stress start on both sides.

## 4. A — adjustment ladder and estimand adjudication

Final 2,000-draw exposed-grid bootstrap results (`within_grid_adjustment.csv`):

| Model | RD | 95% CI | p | Conditional OR | n pairs | n events | grids | discordant |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 | +0.2231 | 0.1621, 0.2841 | <0.001 | 3.700 | 363 | 726 | 358 | 141 |
| M1 | +0.2210 | 0.1602, 0.2808 | <0.001 | 4.698 | 363 | 726 | 358 | 141 |
| M2 | +0.2245 | 0.1637, 0.2843 | <0.001 | 5.336 | 363 | 726 | 358 | 141 |
| M3 | +0.2232 | 0.1588, 0.2894 | <0.001 | 5.236 | 363 | 726 | 358 | 141 |

- The +0.223 result **remains positive and does not attenuate** under M1–M3.
- Adding `gap_months` changes the estimate by less than 0.004.
- Within-grid balance **fails**: max |SMD| 0.175 (`gap_months`), 0.170
  (`stress_duration_months`), 0.155 (`year`). Regression adjustment does not
  rebalance the sample.
- The conditional ORs are secondary, conditioned on 141 discordant pairs, and
  are unstable; they are not compared directly to marginal RDs.
- The correct conclusion is an association robust to measured adjustment, not
  a causal effect. Unmeasured time-varying confounding and selection into the
  matched sample remain.

The v1 time-to-recovery result was reproduced exactly: hazard OR 1.997619
(1.637935, 2.436288) for months 2–6. It is a discrete-time hazard OR, not an
odds ratio of cumulative recovery; non-recovery is censored at month 6.

Sensitivity sets are **between-grid** only; v1 has no within-grid 0.50 SD or
1:3 pair set. Their results are labelled as different estimands in
`adjustment_sensitivity.csv` and `sensitivity_decomposition.csv`.

## 5. B — eight-pattern atlas reconciliation

- Denominator: **13,123 eligible events**.
- Eight mutually exclusive patterns sum to **13,123** and reproduce v1
  (`pattern_count_reconciliation.csv`, all true).
- `all_recovered` = **7,137 (54.4%)**, exactly the 7,137 all-three events.
- The other seven patterns account for 5,986 events.
- The 7,137 set is **not** re-split into eight invented patterns. Its
  informative decomposition is the 13-category recovery-ordering analysis.
- Ordering counts sum to **7,137** in every basin and pooled
  (`ordering_count_reconciliation.csv`, all true).
- Pattern and ordering intervals use 2,000 grid-cluster bootstrap draws.
- v1 multinomial ORs were non-identified `sklearn` class coefficients; v1.1
  recomputes identified reference-class contrasts and reports the ratio
  (`v1_multinomial_reconciliation.csv`). v1 is not modified.

Pooled pattern counts: all 7,137; none 349; NDVI only 346; LST only 345; SM only
726; NDVI+LST 1,786; NDVI+SM 1,284; LST+SM 1,150. Basin shares sum to 100%
within each basin; the full 56-row table is `basin_pattern_distribution.csv`.

## 6. C — decomposition consistency

The six-row `spatial_longitudinal_decomposition.csv` is internally consistent:

- naive pooled RD −0.032928 equals `naive_pooled_comparison.csv`;
- within-grid unadjusted +0.223140 equals M0 in `within_grid_adjustment.csv`;
- within-grid M1 +0.221002 and M2 +0.224476 equal the adjustment ladder;
- all-pairs +0.003436 equals the M0 row of `adjustment_sensitivity.csv`;
- unique grids, pair counts, event counts, covariates, balance, and
  limitation text are populated for every row.

The table is a design decomposition, not a single model. No spatial
heterogeneity, Simpson's-paradox mechanism, or causal claim is made.

## 7. Validation and anti-overreach checks

| Requirement | Status | Evidence |
|---|---|---|
| Outcome coding verified | Pass | 309/228 completions; outcome matches event history both sides |
| Time-to-recovery OR interpretation verified | Pass | 1.997619 reproduced; hazard OR wording in verification table |
| Pair identities and grid clustering verified | Pass | 363 pairs, 358 grids, pair FE clusters on exposed grid |
| Adjusted balance reported | Pass | `balance_recomputed.csv`, `within_grid_covariate_overlap.csv` |
| Sample reconciliation | Pass | 363/726/358; 2,031/4,062; 2,037/4,074; 13,123 |
| Pattern counts and denominators | Pass | eight patterns sum 13,123; ordering sums 7,137 |
| Basin distribution traceable | Pass | 56-row table, each basin sums to its event count |
| Uncertainty accounts for grid dependence | Pass | 2,000-draw exposed-grid bootstrap; two-way analytic diagnostic |
| No excessive causal/mechanistic claims | Pass | `limitations_and_interpretation.md` guardrails |
| v1 unchanged | Pass | 53/53 hashes, 0 missing, 0 mismatches |

## 8. Tests and reproducibility

Final pipeline command:

```
.venv/bin/python -m rebound.research_extensions.recovery_memory.adjudication.pipeline
```

Result: exit 0; runtime about 77 seconds; seed 20261211; 2,000 bootstrap draws.

Focused tests (`tests/test_recovery_memory_adjudication.py`) cover:

- v1 manifest immutability and v1.1 output hashes;
- exact 363 pair identity and outcome coding;
- unadjusted RD and discordance counts;
- matched-sample imbalance (within-grid remains unbalanced; between-grid ≤0.10);
- M0 point estimate and bootstrap CI reproduction;
- M1 point estimate reproduction;
- exposed-grid cluster handling and two-way collapse for within-grid pairs;
- time-to-recovery interpretation;
- eight-pattern counts/denominator, no missing flags, recovery-time coding;
- pattern D association and multinomial identified contrasts;
- basin shares summing to each basin denominator;
- 13-category all-three ordering summing to 7,137;
- six-row decomposition consistency and between-grid sensitivity labelling.

Test results are reported in the completion message and in the command log. The
suite skips cleanly if the pipeline has not been run.

Actual final test results on 2026-12-11:

- focused adjudication tests: **21 passed**;
- full repository suite: **106 passed**.

The focused suite includes a direct check that every v1.1 output hash in
`sha256_manifest.json` matches the file on disk, including the four narrative
documents and all five figures.

## 9. Deliberate deviations and reconciliations

1. **Feasibility 376 vs 363.** 376 is a feasibility grid upper bound; the
   implementation yields 370 individually eligible D1 events and 363 actual
   within-grid pairs. This is documented, not substituted.
2. **Eight patterns vs 7,137.** The eight patterns are defined on all 13,123
   eligible events. The 7,137 all-three set is the `all_recovered` pattern;
   the ordering analysis is the informative decomposition of that subset.
3. **v1 multinomial ORs.** v1 reported exponentiated non-identified class
   coefficients. v1.1 recomputes identified reference-class contrasts; the
   difference is a roughly constant factor of 1.06–1.08 and does not change
   signs or conclusions.
4. **Custom estimators.** `statsmodels` and `lifelines` are not installed; pair
   FE LPM, conditional logit, multinomial logit, cluster covariance, and
   bootstrap are implemented with `numpy`/`pandas`/`scipy` and documented.
5. **No within-grid sensitivity set.** The 0.50 SD and 1:3 sets are
   between-grid; they are not presented as within-grid sensitivity analyses.

## 10. File locations

- Narrative: `results.md`, `methodology.md`,
  `limitations_and_interpretation.md`, `final_audit.md`
- Core tables: `within_grid_adjustment.csv`,
  `within_grid_adjustment_coefficients.csv`, `within_grid_conditional_logit.csv`,
  `within_grid_model_diagnostics.csv`, `within_grid_pair_verification.csv`,
  `within_grid_covariate_overlap.csv`, `balance_recomputed.csv`,
  `naive_pooled_comparison.csv`, `time_to_recovery_verification.csv`
- Decomposition: `spatial_longitudinal_decomposition.csv`,
  `sensitivity_decomposition.csv`, `adjustment_sensitivity.csv`
- Pattern atlas: `recovery_ordering_patterns.csv`,
  `basin_pattern_distribution.csv`, `pattern_d_association.csv`,
  `pattern_d_multinomial.csv`, `v1_multinomial_reconciliation.csv`,
  `pattern_count_reconciliation.csv`, `pattern_denominator_reconciliation.csv`,
  `all_three_recovery_order.csv`, `all_three_ordering_summary.csv`,
  `ordering_count_reconciliation.csv`
- Datasets: `datasets/within_grid_pairs.parquet`,
  `datasets/within_grid_pair_long.parquet`,
  `datasets/pattern_events.parquet`
- Figures: `figures/fig1_adjusted_within_grid.png`,
  `figures/fig2_recovery_patterns.png`, `figures/fig3_basin_patterns.png`,
  `figures/fig4_spatial_longitudinal.png`,
  `figures/fig5_all_three_recovery_order.png`
- Models/manifests: `models/summary.json`, `provenance_manifest.json`,
  `sha256_manifest.json`
- Code: `rebound/research_extensions/recovery_memory/adjudication/`
- Tests: `tests/test_recovery_memory_adjudication.py`

## 11. Final status

The adjudication is complete, reproducible, and read-only with respect to v1.
It supports a robust associational within-grid contrast but not a causal claim,
and it documents the pattern atlas and basin distribution descriptively without
inventing an eight-way split of the 7,137 all-three events.
