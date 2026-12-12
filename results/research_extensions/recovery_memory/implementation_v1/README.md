# Recovery Memory & Twin-Drought — implementation v1

This directory is the Prompt 2 implementation of the approved feasibility package
for the REBOUND Recovery Memory & Twin-Drought research extension. It reads only
the immutable corrected Layer 0/1 and Stage 3 outputs and writes only here:

```
results/research_extensions/recovery_memory/implementation_v1/
├── datasets/     # event history, outcomes, trajectories, matched pairs, phase space
├── tables/       # every reported number, one CSV per table
├── models/       # summary.json, config.json
├── figures/      # figures 1–8 plus fig1_pair_used.csv
├── dashboard/    # pairs.parquet consumed by the Twin Event Inspector
├── README.md
├── methodology.md
├── results.md
├── limitations_and_assumptions.md
├── data_dictionary.md
├── final_audit.md
├── analysis_manifest.json
└── sha256_manifest.json
```

No original data, corrected pipeline output, or protected repository was
modified. The extension does not commit, push, publish, or retrain the delivered
pipeline.

## What was asked and what was implemented

The feasibility package pre-specified four components. The implementation
follows that design rather than re-choosing thresholds, calipers, outcomes, or
splits after seeing results.

| Component | Feasibility status | Implementation |
|---|---|---|
| **A. Twin-drought matching** | Feasible with restrictions (A1 within-grid size-limited; A2 powered fallback) | Implemented: exact basin × S/lat/lon quintile strata, |ΔS| ≤ 0.25 SD, optimal 1:1 assignment without replacement; A1 within-grid and A2 between-grid; 0.50 SD and 1:3-with-replacement sensitivities |
| **B. Decoupling of recovery times** | Feasible with restrictions (selection on all-three recovery) | Implemented: all-three completion set (n = 7,137), gap 0–4 months, OLS sensitivity, ordered logit, 8-pattern multinomial, indicator-specific times |
| **C. Compound recovery memory** | Associational main effect feasible with restrictions; interaction exploratory | Implemented: linear-probability completion models with cluster-robust inference, overlap/support diagnostics, spline sensitivity, descriptive S × D surface |
| **D. Validation & leakage** | Feasible with restrictions; incremental claim exploratory | Implemented: temporal holdout (primary ≤2012 plus pre-specified ≤2010 and ≤2014 sensitivities), leave-one-basin-out (LOBO), permutation negative control, future-severity placebo, next-D leakage positive control, leakage audit |
| **Exploratory phase space** | Exploratory only; tipping/irreversibility not feasible | Implemented descriptively and labelled exploratory; no hysteresis, tipping, or irreversibility claim |

## Headline numbers (all from generated tables)

- 102,294 grid events reconstructed; 37,963 assessable; 29,096 with a known prior
  state; **13,123 eligible events**; **2,103 D1** (prior NDVI non-recovery) and
  **11,020 D0**.
- Seven feasibility quantities reproduce exactly; see
  `tables/feasibility_reconciliation.csv`.
- **Within-grid:** 370 D1 events individually eligible, **363 matched pairs**
  (363 unique exposed events, 358 unique grids). The feasibility's 376 is an
  upper bound that counts every D1 event in a grid once the first D1 has a
  candidate; it is reported for reconciliation, not substituted for the design.
- **Between-grid:** **2,031 matched pairs** (2,031 unique exposed events, 1,822
  grids); 72 unmatched (7 had no exact stratum, 65 exhausted the caliper).
- **Preferred all-pairs set:** 2,037 pairs. Pooled NDVI completion risk
  difference +0.003 (95% CI −0.022 to 0.030).
- Pooled within-grid NDVI completion difference **+0.223** (0.168 to 0.283) and
  pooled between-grid **−0.027** (−0.052 to −0.002). The two designs disagree in
  sign; neither is a causal effect, and the within-grid set is not balanced.
- Experiment B pooled gap mean 1.907 months (median 2); D coefficient −0.017
  (−0.099 to 0.066); ordered-logit D OR 0.976 (0.874 to 1.091).
- Experiment C pooled NDVI D coefficient −0.026 (−0.045 to −0.008); S × D
  interaction ≈ 0 (−0.020 to 0.019).
- Experiment D pooled out-of-fold AUC delta +0.0016 (0.0006 to 0.0029);
  permutation p = 0.15; future-severity placebo delta −0.0015; next-D leakage
  control delta +0.503 (AUC 1.000), as expected from the mechanical coupling.

Read `results.md` for the complete set and `limitations_and_assumptions.md`
before using any number.

## Reproduce

From the repository root, with the existing virtual environment:

```bash
.venv/bin/python -m rebound.research_extensions.recovery_memory.pipeline
.venv/bin/python -m pytest tests/test_recovery_memory_extension.py -q
.venv/bin/python -m rebound.research_extensions.recovery_memory.manifests   # after docs edits
```

The pipeline is deterministic (seed 20261210), takes roughly 10–13 minutes, and
regenerates every dataset, table, figure, model summary, and both manifests. It
stops with an error if the feasibility reconciliation fails, rather than
continuing with a different sample.

## Dashboard

The Twin Event Inspector is available at
`app/pages/2_Twin_Event_Inspector.py` and through:

- `GET /api/recovery-memory/summary`
- `GET /api/recovery-memory/pairs?basin=...&set=...&limit=...`
- `GET /api/recovery-memory/pairs/{pair_id}`
- `GET /api/recovery-memory/docs/{name}`

Every plotted point is a real event/grid ID from
`datasets/trajectories.parquet`. The page labels observed, derived, estimated,
and exploratory content separately.

## Key qualifications

- Observational and associational. No causal, tipping, irreversibility, or
  intervention claim is supported.
- Censored at month 6 is not failure and not recovery; censoring is retained.
- Mahanadi is a 1,102-grid limited-AOI pilot, not full-basin coverage.
- Kaveri excludes 8 soil-moisture-incomplete grids; they are not imputed.
- `grid_id` is only unique within a basin; key by `(basin, grid_id)`.
- The within-grid matched set fails balance for stress duration, gap, and year;
  do not describe it as balanced.
- `statsmodels` and `lifelines` were unavailable; estimators are implemented in
  `stats.py`. The substitutions are documented in `methodology.md`.
