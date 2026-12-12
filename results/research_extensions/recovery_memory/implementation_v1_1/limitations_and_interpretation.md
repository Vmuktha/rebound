# Limitations and interpretation — implementation v1.1

This document states what the v1.1 adjudication can and cannot support. It is
part of the deliverable and should be read with `results.md` and
`methodology.md`. All estimates are associational. No causal, mechanistic, or
policy claim is made.

## 1. Headline interpretation

**A.** The within-grid contrast is **+0.223** (95% grid-cluster bootstrap CI
0.162, 0.284). It remains positive and essentially unchanged after the
pre-specified measured-covariate ladder: M1 +0.221 (0.160, 0.281), M2 +0.224
(0.164, 0.284), M3 +0.223 (0.159, 0.289). The association is therefore not
explained by measured stress duration, calendar year, severity, season, the
inter-event gap, or pre-event observation coverage.

That robustness does **not** make the estimate causal or clean. The matched
sample is unbalanced on `stress_duration_months` (−0.170), `gap_months`
(−0.175), and `year` (−0.155), with a maximum absolute SMD of 0.175. The design
is restricted to grids that contain both D levels and can be matched. The pair
fixed effect absorbs grid-invariant confounders but not unmeasured,
time-varying conditions that differ between the two events in the same grid.

**B.** The eight patterns are mutually exclusive and sum to 13,123. All-three
recovery is the largest pattern at 7,137 (54.4%). The 7,137 all-three events
are exactly the `all_recovered` pattern; they are not a separate eight-pattern
denominator. Among them, NDVI is often earliest or tied-earliest, but ties are
common (72.7% of all-three events have at least one tie). Pattern shares and
ordering differ descriptively across basins, with the Mahanadi pilot a clear
outlier and a very small D1 sample.

**C.** The six-row decomposition shows that the sign of the contrast depends on
the design and estimand: naive pooled −0.033, between-grid −0.027, within-grid
+0.223, all-pairs +0.003. This is a design-sensitivity result, not evidence of
a single effect that changes causally across space.

## 2. Limitations of the within-grid design (A)

1. **Balance fails.** The 363-pair sample is not balanced on duration, gap,
   year, or pre-event coverage. Regression adjustment changes the D estimate
   only slightly and does not rebalance the sample. The reported maximum
   matched-sample SMD remains 0.175 across M0–M3.
2. **Selection into the pair sample.** Only D1 events with a same-grid D0
   caliper candidate enter the within-grid design. These grids and events may
   differ from the full eligible population. The estimate is local to the
   matched pairs, not a population average.
3. **Unmeasured time-varying confounding.** The pair fixed effect removes
   fixed grid differences, but management, irrigation, land use, disturbance,
   sensor/retrieval conditions, and other time-varying factors can differ
   between the two events and remain uncontrolled.
4. **The gap is on a plausible pathway.** `gap_months` can mediate or reflect
   the inherited state and event timing. M2 is therefore a different estimand
   (a more direct contrast), not a cleaner confounder adjustment. The fact that
   adding gap does not move the estimate is informative about sensitivity, not
   proof that timing is irrelevant.
5. **Pre-event indicator means are unsuitable adjustments.** The 12-month
   pre-window can begin after the preceding event, so those means can lie on
   the inherited-state pathway. They were deliberately excluded from M3.
6. **LPM functional form.** The primary model is a linear probability model
   with pair fixed effects. It estimates a risk difference directly but does
   not constrain predictions to [0,1] and imposes linear covariate adjustment.
   The conditional logit is a secondary check and discards concordant pairs.
7. **Conditional-logit instability.** The conditional OR is based on 141
   discordant pairs and ranges from 3.7 to 5.3 across models with wide
   bootstrap intervals (e.g. 3.23–17.10 in M3). It should not be read as a
   precise effect size or compared directly to the marginal RD.
8. **Conditioning.** The M1–M3 design matrices are ill-conditioned
   (condition number 2,640 in M1 and about 95,000 in M2–M3). Covariate
   coefficients are not interpreted; only the D contrast is reported.
9. **Censoring.** Non-recovery is administratively censored at month 6.
   Censoring is not failure and is not a late recovery. Completion and
   time-to-recovery answer different questions.
10. **No causal identification.** The result is consistent with a true
    within-grid association, with residual confounding, or with a combination.
    The adjudication cannot distinguish these.

## 3. Limitations of the between-grid and all-pairs designs (C)

11. **Different estimand.** Between-grid pairs compare different locations in
    the same basin. They answer a different question from same-grid pairs.
    Their near-null/slightly negative result does not contradict the
    within-grid result and does not estimate the same quantity.
12. **All-pairs mixes designs.** The preferred all-pairs set contains 363
    within-grid and 1,674 between-grid pairs. It is dominated by between-grid
    pairs, so its near-null result is close to the between-grid result. It is
    not a single homogeneous design.
13. **Repeated control grids.** Control grids recur in the between-grid sets
    (194 of 2,031 primary between-grid pairs). Two-way analytic clustering is
    reported as a diagnostic; the primary interval remains the exposed-grid
    bootstrap.
14. **Naive pooling is confounded.** The naive D1−D0 contrast mixes events
    across grids and is not a matched or adjusted comparison. It is included
    only to document the unadjusted starting point.
15. **No formal spatial test.** The decomposition does not test spatial effect
    modification. Differences across rows should not be described as spatial
    heterogeneity or as a Simpson's-paradox mechanism.
16. **Sensitivity sets are between-grid.** The 0.50 SD caliper and 1:3
    replacement sets are between-grid redesigns. No within-grid 0.50 SD or 1:3
    pair file exists in v1, so these sets cannot adjudicate the within-grid
    estimate and are labelled accordingly.

## 4. Limitations of the pattern atlas (B)

17. **Operational labels only.** `ndvi_only`, `lst_only`, `sm_only`, and the
    combination labels are descriptions of three binary recovery outcomes.
    They are not mechanistic categories and do not identify subsoil moisture,
    irrigation, land management, or "false canopy recovery".
18. **All-three denominator.** The eight patterns are defined on all 13,123
    eligible events. The 7,137 all-three events are the `all_recovered`
    pattern, not an alternative eight-pattern denominator. Any eight-way split
    of the 7,137 would be fabricated.
19. **Recovery flags versus times.** Recovery flags are observed for all
    13,123 eligible events; recovery times are observed only when the indicator
    recovered. NDVI, LST, and SM have 2,570, 2,705, and 2,826 censored events,
    respectively. Censoring is retained.
20. **Ties are common.** Among all-three events, 5,192 (72.7%) have at least
    one tie and 1,323 (18.5%) recover on all three indicators in the same
    month. Ordering shares are descriptive and sensitive to the one-month
    resolution of the recovery time.
21. **Grid-clustered uncertainty.** Pattern-share and D-difference intervals
    resample grids, not individual events. This is appropriate for spatial
    dependence but means the effective number of independent units is smaller
    than the event count.
22. **Multinomial identification.** v1 reported non-identified `sklearn`
    multinomial class coefficients. v1.1 recomputes identified contrasts
    relative to `all_recovered`. The two sets of ORs differ by a roughly
    constant factor of about 1.06–1.08; signs and qualitative conclusions are
    unchanged. v1 is not modified.
23. **No multiplicity correction.** Many pattern, basin, and ordering
    contrasts are reported. Intervals are descriptive and not adjusted for
    multiple comparisons. Isolated borderline intervals should not be
    over-interpreted.
24. **Basin imbalance.** Basin sample sizes range from 454 (Mahanadi pilot) to
    4,686 (Kaveri). Mahanadi has only 31 D1 events and is a 1,102-grid
    limited-AOI pilot; its pattern shares and its all-recovered D RD (−0.254)
    are not a geographic validation of the other basins.
25. **Descriptive basin differences.** Basin pattern shares differ visibly,
    but no ranking, transfer claim, or formal basin interaction test is made.

## 5. Data and provenance limitations

26. **Frozen v1 inputs.** v1.1 does not independently revalidate the Layer 0/1
    data, the event construction, the matching algorithm, or the v1 leakage and
    placebo analyses. It verifies v1's output hashes and reproduces its key
    quantities; it treats v1's upstream validation as prior evidence.
27. **Missingness is retained.** No imputation is performed. Complete-case
    exclusions are counted. Mahanadi remains a limited-AOI pilot and Kaveri
    remains complete-case after excluding 8 SM-incomplete grids.
28. **No new data.** No external data were downloaded, and no new event,
    pair, or pattern was invented.
29. **Single primary outcome.** The primary outcome is NDVI completion. LST,
    SM, and the pattern outcomes are secondary/descriptive. The composite
    `recovery_failure` is near-saturated and excluded.
30. **Time-to-recovery OR interpretation.** The reproduced v1 OR 1.998
    (1.638, 2.436) is a discrete-time hazard odds ratio per month for months
    2–6, not an odds ratio of cumulative recovery. It should not be described
    as "twice as likely to recover".
31. **Bootstrap p-values.** Bootstrap p-values are two-sided percentile
    summaries with 2,000 draws. They are descriptive and can be zero to printed
    precision; use the confidence interval for interpretation.

## 6. Interpretation guardrails

Use:

- "associated with" / "higher completion among matched pairs";
- "the contrast depends on the design and estimand";
- "not attenuated by the measured adjustment ladder";
- "descriptively different across basins";
- "operational recovery pattern".

Avoid:

- "causes", "drives", "leads to", "effect of inherited state";
- "clean within-grid effect" or "controlled for confounding";
- "spatial heterogeneity", "Simpson's paradox", "the effect reverses across
  space";
- "subsoil moisture", "irrigation", "management", "false canopy recovery",
  "ecological false recovery", "collapse", or "irreversibility";
- "the eight patterns of the 7,137 events";
- "twice as likely to recover" for the time-to-recovery OR.

## 7. Bottom line

The adjudication supports a robust **association** between prior NDVI
non-recovery and higher subsequent NDVI completion among same-grid matched
pairs, but the design is selected, unbalanced, and vulnerable to unmeasured
time-varying confounding. The between-grid/all-pairs contrasts are near null or
slightly negative and answer a different question. The eight-pattern atlas and
the all-three ordering analysis are descriptive: all-three recovery is the
largest pattern, NDVI is often early or tied-early, ties are common, and basin
distributions differ without supporting a causal or mechanistic story.
