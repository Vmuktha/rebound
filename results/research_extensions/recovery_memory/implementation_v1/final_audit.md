# Final audit — Recovery Memory & Twin-Drought implementation v1

Date: 2026-12-11. Repository: `rebound-public`. No commit, push, or publication
was made. The delivered corrected pipeline and original data were not modified.

## 1. Required deliverable checklist

| Requirement | Status | Evidence |
|---|---|---|
| `README.md` | Present | This directory |
| `methodology.md` | Present | Design, estimators, deviations |
| `results.md` | Present | Actual counts and uncertainty |
| `limitations_and_assumptions.md` | Present | 31 numbered limitations |
| `data_dictionary.md` | Present | Inputs, datasets, tables, models, figures |
| `analysis_manifest.json` | Present | Generated from files on disk |
| `sha256_manifest.json` | Present | Input and output hashes |
| Datasets (Parquet preferred) | Present | 7 dataset files (6 Parquet, 1 CSV) |
| Figures | Present | 8 PNG + companion CSV |
| Tests | Present | `tests/test_recovery_memory_extension.py` |
| Rerunnable pipeline | Present | `rebound/research_extensions/recovery_memory/pipeline.py` |
| Deterministic seeds/config | Present | `config.py`, `models/config.json` |
| Twin Event Inspector | Present | `app/pages/2_Twin_Event_Inspector.py` + 4 API routes |
| Final audit | This file | — |

## 2. Feasibility fidelity

The feasibility package was treated as authoritative. Thresholds, calipers,
outcomes, eligibility, and the primary temporal split were copied, not
re-selected.

- **7/7 feasibility quantities reproduce exactly**:
  13,123 eligible; 2,103 D1; 11,020 D0; 7,137 all-three; 102,294 events;
  37,963 assessable; 29,096 prior-known. The pipeline raises an error if any of
  these fail, before modelling.
- Primary exposure: prior **NDVI** non-recovery. Primary outcome: NDVI
  completion. The composite `recovery_failure` is excluded as near-saturated.
- Caliper 0.25 SD; primary 1:1 without replacement; 0.50 SD and 1:3 with
  replacement are sensitivities only.
- Temporal primary split ≤2012; the pre-specified ≤2010 and ≤2014 sensitivity
  splits are also run. Their eligible period counts reproduce exactly:
  5,672/7,451 and 8,168/4,955.
- No threshold, outcome, basin, or split was changed after seeing results.

## 3. Design counts actually used

| Quantity | Value |
|---|---:|
| Eligible events | 13,123 |
| D1 / D0 | 2,103 / 11,020 |
| Within-grid pairs | 363 |
| Within-grid unique exposed events | 363 |
| Within-grid unique exposed grids | 358 |
| D1 individually eligible within-grid | 370 |
| Feasibility within-grid upper bound | 376 |
| Between-grid pairs | 2,031 |
| Between-grid unique exposed events | 2,031 |
| Between-grid unique exposed grids | 1,822 |
| Between-grid unmatched | 72 (7 no stratum; 65 caliper exhausted) |
| Preferred all-pairs | 2,037 |
| All-three recovery-time events | 7,137 |
| Phase-space candidates / gap-free | 7,137 / 5,281 |
| Temporal primary train/test | 6,827 / 6,296 |
| Temporal modelled rows (primary) | 6,801 / 6,180 |
| LOBO pooled test rows | 12,981 |
| Next-assessable placebo rows | 4,252 (4,223 modelled) |

The 376 is explicitly reported as a feasibility upper bound, not as a pair
count. The 2,031 between-grid pairs are not 2,031 independent grids; 1,822
unique exposed grids and repeated events are reported.

## 4. Statistical integrity

- No future information in predictors. D and `prior_max_srri` are measured
  before the current stress start; S is measured during current stress before
  the recovery window; controls are pre-event. `leakage_audit.csv` records this.
- No outcome-derived predictor. `max_srri`, recovery flags, current-event
  failure flags, and Stage 3 `afri`, `lambda_r`, `srri`, and `failure_frequency`
  are excluded from primary models.
- No imputation. Missing outcomes, prior states, and indicators remain missing.
  Kaveri's 8 SM-incomplete grids are excluded, not filled.
- Censoring is explicit. Non-recovery is censored at month 6 in time-to-recovery
  and KM analyses and is not counted as recovery or failure. The KM month-6
  cumulative recovery equals the observed completion proportion (tested).
- Cluster inference. Paired effects resample exposed grids; OLS/logit use
  grid-cluster robust covariance. Pair counts and unique clusters are both
  reported.
- Bootstrap p-values are descriptive; no multiple-comparison correction is
  applied. This is stated in the limitations.

## 5. Validation results and honest reading

- Temporal NDVI ΔAUC: +0.0136 (0.0102, 0.0170) for ≤2010; +0.0020 (−0.0009,
  0.0051) for the primary ≤2012; −0.0002 (−0.0039, 0.0034) for ≤2014. The
  increment is **split-dependent**, not stable.
- LOBO pooled ΔAUC +0.0016 (0.0006, 0.0029); only Sabarmati and the Mahanadi
  pilot exclude zero individually.
- Permutation p = 0.15 (200 permutations).
- Future-severity placebo ΔAUC −0.0015 (near null).
- Next-D “placebo” ΔAUC +0.503 (AUC 1.000) because next D is exactly
  1 − current NDVI recovery (4,252/4,252). It is labelled a leakage positive
  control, not a placebo.
- Prior-two comparison ΔAUC +0.0014.
- Calibration slopes are far from 1 in several folds; probabilities are not
  well calibrated.

The validation supports only a small, unstable incremental association. It does
not support a causal recovery-memory effect, a general decoupling mechanism, a
compound-fragility threshold, or irreversibility.

## 6. Basin qualifications

- Mahanadi is a **1,102-grid limited-AOI pilot** with 454 eligible events and 31
  D1. It is not full-basin coverage and is not a geographic validation of the
  other basins. Its 25 between-grid pairs and 3 within-grid pairs are small.
- Kaveri is complete-case after excluding 8 SM-incomplete grids.
- “Available-data” coverage is the corrected Layer 0 coverage, not independently
  established complete geographic basins.
- Basin effects differ substantially in size and sometimes sign; no ranking or
  transfer claim is made.
- Within-grid balance fails for `stress_duration_months` (−0.170), `gap_months`
  (−0.175), and `year` (−0.155). Between-grid balance is within 0.079. The
  within-grid contrast must not be described as balanced.

## 7. Deviations, substitutions, and not-implemented items

| Item | Resolution |
|---|---|
| Within-grid 376 vs actual pairs | Reported as 370 individually eligible / 363 matched; 376 retained as feasibility upper bound. Reconciled, not substituted. |
| `statsmodels`/`lifelines` unavailable | Cluster-robust OLS/logit, ordered logit, discrete-time survival implemented in `stats.py`; documented in `analysis_manifest.json` and methodology. |
| Next-D placebo structurally coupled | Replaced by next-event severity as the valid placebo; next-D reported as a leakage positive control. |
| Temporal sensitivity splits | Implemented and labelled (`split_role`), not dropped. |
| Optional random date-shift placebo | Not implemented; would break event-window structure. Documented. |
| Hysteresis/tipping/irreversibility | Not feasible with this design; phase space is descriptive only. No such claim is made. |
| Causal effect of D | Not identifiable; no causal claim is made. |

## 8. Dashboard and API

- Routes: `/api/recovery-memory/summary`, `/pairs`, `/pairs/{pair_id}`,
  `/docs/{name}`; health reports `recovery_memory`.
- The summary endpoint exposes reconciliation, sample flow, matching counts,
  exposure sensitivity, pooled effects, and the document list.
- Pair endpoints return real `pair_id`, `event_key`, `grid_key`, grid/event IDs,
  start dates, D, severity, and real monthly trajectory rows. Provenance labels
  distinguish observed grid-months, derived geometry/RRM bands, estimated
  pair-level effects (aggregate only), and exploratory phase space.
- API tests spin up the real server, fetch a summary, list real Godavari
  within-grid pairs, fetch one pair detail, and confirm a populated trajectory;
  an unknown pair returns 404.

## 9. Test evidence

```
.venv/bin/python -m pytest tests/test_recovery_memory_extension.py -q
15 passed in 2.10s

.venv/bin/python -m pytest -q
85 passed in 5.21s
```

No tests failed. The focused tests cover: eligibility/exposure counts, no future
information, censoring semantics, all-three phase-space candidate set,
within/between caliper and identity, pair uniqueness, exposure sensitivity,
KM censoring, time-to-recovery censoring counts, next-D leakage, store/API, docs/health, and
404 handling.

## 10. Pipeline execution

- Command:
  `.venv/bin/python -m rebound.research_extensions.recovery_memory.pipeline`
- Exit status: **0**.
- Runtime: **792.7 s**.
- Log: `/tmp/recovery_pipeline_v3.log`.
- Warnings: sklearn `multi_class` deprecation only; no failures.
- Manifests: generated by the pipeline and regenerated after documentation so
  the SHA-256 inventory covers every final file.

## 11. Protected outputs and repository state

- `git diff --stat -- results/corrected` is empty; no corrected Layer 0/1,
  Stage 3/4/5 output, or original data file was modified.
- `git status --porcelain results/corrected` is empty.
- `_superseded/` was not touched.
- No commit, push, or publication was made. The last commit remains
  `67984e9` (2026-12-07).
- Pre-existing tracked modifications under `app/` and `layer1_recovery/` belong
  to the earlier completed task and were not introduced or reverted by this
  extension. The only new app file from this work is
  `app/pages/2_Twin_Event_Inspector.py`.

## 12. Residual issues and safe-use statement

1. The within-grid result is large but unbalanced; do not cite it as a clean
   within-grid effect.
2. The temporal increment is split-dependent; do not cite a single validation
   number without the split.
3. Mahanadi is a pilot; do not generalise its signs or magnitudes.
4. The multinomial and ordered-logit intervals use coarse bootstrap draws.
5. `p`-values are unadjusted and descriptive.
6. No causal, tipping, irreversibility, or intervention claim is supported.

**Safe summary:** the extension reproduces the feasibility sample exactly,
implements every feasible component, documents the one structurally invalid
placebo, and finds small, design-sensitive, associational differences in
recovery completion. It does not establish recovery memory as a causal
mechanism.
