# Limitations and assumptions — implementation v1

The extension is an associational analysis of observed recovery behavior. The
following limitations apply to every table and figure. They are not boilerplate:
each one changes how a result should be read.

## 1. Design and inference

1. **No causal identification.** Twin-drought matching balances observed
   covariates inside a caliper; it does not randomise D. Unmeasured
   time-varying confounders, land management, irrigation, and disturbance can
   differ between an unresolved and a recovered prior event. No result is a
   causal effect of "recovery memory" or of antecedent deficit.
2. **Within-grid and between-grid designs disagree.** Pooled within-grid NDVI
   completion is +0.223 (0.168 to 0.283); pooled between-grid is −0.027 (−0.052
   to −0.002); the preferred all-pairs set is +0.003 (−0.022 to 0.030). The
   within-grid set controls grid identity but is small and is **not balanced**;
   the between-grid set is larger and better balanced but compares different
   grids. The disagreement is itself a finding about design sensitivity, not
   evidence for either sign.
3. **Within-grid balance fails.** After matching, |SMD| exceeds 0.10 for
   `stress_duration_months` (−0.170), `gap_months` (−0.175), and `year`
   (−0.155) in the pooled within-grid set. The within-grid contrast therefore
   mixes the exposure with event timing and duration. It must not be described
   as a clean within-grid comparison.
4. **Matching caliper.** The pre-specified caliper is 0.25 within-basin SD of
   `S_z`. Sensitivity runs use 0.50 SD and 1:3 with replacement; they do not
   repair imbalance in other covariates.
5. **Repeated events are not independent.** A grid can contribute several
   events and several pairs. We cluster bootstrap on the exposed grid and report
   unique exposed events and grids separately. The 13,123 events are **not**
   13,123 independent units.
6. **p-values.** Binary/continuous paired effects now report a two-sided
   percentile-bootstrap p-value for a zero difference. It is descriptive and is
   not adjusted for multiple outcomes or basins. Time-to-recovery intervals are
   cluster-robust logit intervals, not bootstrap p-values.

## 2. Exposure, outcome, and censoring

7. **Exposure is one indicator.** D is prior **NDVI** non-recovery. Alternative
   exposures (all-three non-recovery, none recovered, persistent degradation,
   slow recovery, high prior SRRI) are reported descriptively and give different
   prevalences and crude contrasts. They are not interchangeable.
8. **Selection on all-three recovery.** Experiment B uses the 7,137 events with
   all three recovery times observed. That set is selected on the outcome
   (54.4% of eligible events); gap results do not generalise to events where an
   indicator never recovered or was censored.
9. **Censoring is not failure.** An assessable event that does not recover by
   month 6 is administratively censored. It is not a "late recovery", not a
   "failure", and not an infinite time. Recovery-time and gap analyses condition
   on observed completion; the completion analyses retain non-recovery as 0.
10. **Recovery definition is operational.** "Recovery" means two consecutive
    in-envelope months within six months under the corrected RRM envelope. It is
    not a ecological recovery judgment; changing the envelope or tau would change
    the outcome.
11. **Composite failure excluded.** `recovery_failure` is near-saturated
    (OR of delayed/false/persistent flags). It is not used as a primary outcome.
12. **Missingness is retained.** There is no imputation of NDVI, LST, soil
    moisture, RRM baselines, prior states, or outcomes. Unknown inherited states
    remain unknown and are excluded from D-based models. Kaveri's 8
    soil-moisture-incomplete grids are excluded, not filled.

## 3. Basins and coverage

13. **Mahanadi is a pilot.** It has 1,102 grids, 454 eligible events, 31 D1, and
    only 3 within-grid pairs. It is reported but must not be treated as
    full-basin coverage or as a geographic validation of the other basins.
14. **Six basins only.** LOBO is leave-one-basin-out among these six, not
    geographic generalisation. Pooled models include basin fixed effects;
    between-basin heterogeneity remains.
15. **Coverage is available-data.** "Available-data" means the corrected Layer 0
    coverage, not independently established complete geographic basin coverage.
    Dryland mapping, cloud gaps, and sensor differences are not corrected here.
16. **Basin differences are large.** Within-grid effects range from +0.16
    (Kaveri) to +0.33 (Godavari) and are imprecise in small basins; between-grid
    effects are near zero to negative, with Mahanadi at −0.28 (−0.48 to −0.12)
    on 25 pairs. Pooled estimates hide this heterogeneity. No basin ranking or
    transfer claim is supported.

## 4. Model-specific limitations

17. **Linear probability models.** Binary outcomes are modelled as linear
    probability for interpretable risk differences; fitted values can fall
    outside [0,1]. This is a convenience, not a claim that the outcome is linear.
18. **Estimator substitutions.** `statsmodels`/`lifelines` are unavailable;
    cluster-robust OLS/logit, ordered logit, and discrete-time survival are
    implemented in `stats.py`. Numerical results may differ slightly from those
    packages, but the estimands and pre-specified structure are unchanged.
19. **Ordered and multinomial models are expensive.** Their bootstrap uses 200
    draws (vs 2,000 for paired effects), so their intervals are coarser.
20. **Compound interaction is exploratory.** The pooled S × D NDVI interaction is
    −0.001 (−0.020 to 0.019); per-basin intervals are wide and inconsistent in
    sign. The surface is descriptive; unsupported D=1 cells are marked and must
    not be interpreted. No threshold, tipping point, or synergy claim follows.
21. **Support is not matching.** The overlap coefficient (pooled 0.962; basin
    range 0.742–0.962) describes the S distributions. It does not mean 96% of
    events are matched, and it does not validate the matched sample.
22. **Phase space is geometry, not mechanism.** Loop area, orientation, and
    return distance are descriptive projections of noisy monthly observations.
    The design cannot identify hysteresis, alternative stable states, tipping,
    or irreversibility. Those claims are not feasible with these data.
23. **Temporal validation is modest.** The primary temporal AUC delta is +0.0020
    (−0.0009 to 0.0051); pooled LOBO is +0.0016 (0.0006 to 0.0029); the
    permutation p-value is 0.15. The incremental signal is small and not robust
    across every basin. Calibration slopes are frequently far from 1, so
    probabilities are not well calibrated.
24. **Placebo interpretation.** The feasibility's next-D placebo cannot be used:
    next D is exactly 1 − current NDVI recovery (4,252/4,252). Its near-perfect
    AUC is a leakage demonstration, not evidence of a real effect. The valid
    future-severity placebo is null (−0.0015), and the distant prior2 comparison
    is near null (+0.0014); neither proves absence of confounding.
25. **Multiple comparisons.** Four outcomes, six basins, and several sets are
    reported. No family-wise or false-discovery correction is applied; isolated
    nominally significant cells should be treated cautiously.
26. **Optional temporal placebo not implemented.** Random date shifting was
    optional in the specification and would break event-window structure. It is
    documented as not implemented rather than approximated.

## 5. Data-quality assumptions

27. **Event boundaries are accepted as delivered.** The extension reconstructs
    events from the corrected Layer 1 summaries; it does not re-detect stress
    episodes. Errors in Layer 0/1 boundaries propagate.
28. **Layer 1 envelopes and recovery flags are accepted.** RRM baselines,
    envelope widths, and recovery flags are treated as the corrected pipeline's
    definitions, not re-estimated.
29. **Grid coordinates are structural.** Stage 3 latitude/longitude are used
    only for stratification. No Stage 3 outcome-derived aggregate enters a
    predictor.
30. **Year and month are controls, not causes.** Start year and calendar month
    are measured at event start. They absorb trend and season but do not
    identify temporal mechanisms.
31. **`grid_id` uniqueness.** Every key includes `basin`; using bare `grid_id`
    would silently merge grids across basins.

## 6. What would be needed for stronger claims

- A design with exogenous or quasi-random variation in antecedent state.
- Independent, out-of-sample basins and periods, with pre-registered outcomes.
- Better balance on event timing and duration, or restriction to a design where
  those are fixed.
- A validated recovery definition and explicit treatment of censoring in the
  gap estimand.
- Mechanism data (management, irrigation, vegetation composition) rather than
  more elaborate geometry on the same three indicators.

Until then, the correct summary is: the data show small, design-sensitive,
associational differences in recovery completion; they do not establish
recovery memory, decoupling as a mechanism, compound fragility, or irreversibility.
