# Methodology and provenance status

## Status of historical claims

The following are historical outputs, not validated claims in this repository: published curvature values, AFRI AUC values, intervention escape percentages, and structural-stability scores. The preserved summaries record what was present in the audited workspace.

The provenance audit found that the codebase has multiple curvature implementations with different models and risk selections; the Table-II-style bootstrap script is a third implementation. The current AFRI workflow evaluates a predictor whose components overlap with the construction of its labels. The intervention backend output does not fully agree with the published Mahanadi percentage, and the Streamlit slider uses a separate display calculation. The structural-stability routine has unseeded perturbations and a proxy perturbed-label formulation.

These observations are documentation, not corrections. Any revised definition, model, threshold, random seed, validation split, or reported result requires an approved corrected-research protocol and a new run manifest.

## Required separation for future work

- Preserve historical input/output artifacts in an immutable publication archive.
- Implement faithful reproduction in an isolated branch or environment with pinned inputs and recorded seeds.
- Implement scientific corrections only after researcher approval, with new output paths and explicit comparison to the historical method.
