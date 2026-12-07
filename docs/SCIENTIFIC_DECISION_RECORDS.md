# Scientific decision records

## SD-001: Preserve two research tracks

The imported scripts and `results/published/` remain the paper-reproduction evidence track. Corrected logic is isolated in `rebound/corrected/` and does not write results. No historical formula, output, or dashboard artifact has been overwritten.

## SD-002: Curvature target and risk surface

Current scripts regress `srri_pct` from features that include SRRI components; `curvature_quantification.py` also includes `srri_pct` itself. This is target leakage. Corrected curvature code rejects target/feature lineage overlap, uses actual coordinates in numerical derivatives, and masks by an explicit probability surface at `P >= 0.90`, not by an upper-right coordinate quadrant. Researcher approval is required to select an independent target, define the probability surface, choose model hyperparameters, and select a conditional reference profile.

## SD-003: AFRI

The current builder falls back to `failure_frequency_pct` when cluster labels are absent, although the published description calls for cluster-based regional elasticity. Corrected AFRI requires supplied cluster labels and an explicit cluster event-history field. It rejects independent-AUC claims when label and AFRI lineages overlap. A valid independent outcome dataset and label definition remain required.

## SD-004: ML validation

Current leave-one-basin-out code keeps a basin separate but uses features ancestral to `extreme_fragility`, which is itself derived from `srri_pct`. Corrected ML rejects lineage overlap and requires two classes in both train and held-out data. Temporal validation cannot be performed on the current grid-aggregate table because it has no time axis.

## SD-005: Structural stability

Current stability code uses unseeded noise and compares the original `extreme_fragility` label with a different perturbed proxy. Corrected stability requires a seed, the same label function before and after perturbation, and returns percentile confidence limits. A researcher must approve the noise model and canonical label function.

## SD-006: Intervention interpretation

The backend intervention script models in-sample SRRI scores, while the Streamlit page applies a separate multiplicative SRRI slider calculation. Neither is a causal estimate and they are not numerically equivalent. Corrected utilities call threshold crossings an illustrative scenario and do not connect to the historical dashboard. An intervention estimand, exposure model, and validation design require approval.

## SD-007: Layer 0 and Layer 1

The paper's operational values are recorded in `rebound/reproduction/paper_spec.py`. The imported implementations retain unresolved choices, including baseline sample filtering and failure thresholds. They remain unchanged pending researcher selection of a faithful-reproduction version and a corrected-method protocol.

## SD-008: Corrected event continuity under missing observations

The paper defines stress offset using consecutive non-stress months. The historical DataFrame helper increments a row counter and can bridge a missing calendar month after complete-case filtering. The Phase 5 corrected Layer 0 runner treats a missing complete-case month as a discontinuity: it resets stress-offset and recovery-window continuity. This is a transparent implementation of calendar consecutiveness, not a change to the historical evidence track. It is recorded in each Phase 5 run manifest; confirmation is required before it becomes a canonical research method.
