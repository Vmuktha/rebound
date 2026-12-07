# Architecture

## Current implementation flow

`data/preprocessed/preprocess_grid_csv.py` prepares grid CSV inputs. `layer0_stress/grid/run_layer0_grid.py` constructs grid-level stress and `layer0_stress/grid/aggregate_to_basin.py` aggregates it. The recovery layer is implemented in `layer1_recovery/rrm/`, `layer1_recovery/debt/`, and `layer1_recovery/failure/`; the `experiments/run1.py` through `run4.py` entry points exercise basin-specific recovery configurations.

The research-analysis scripts consume derived feature tables outside this repository: `analysis/core/build_normalized_grid_features.py` builds the all-basin table; curvature, continuous surface, clustering, AFRI, intervention, and stability scripts consume or extend that table. `app/rebound_app.py` is a Streamlit interface that reads files through relative paths outside the app directory.

## Deliberate boundaries

The repository contains source code, compact historical summaries, and documentation only. It does not contain a complete runnable data release. Code has not been reorganized, corrected, or converted into a package because doing so would change the evidence being preserved.

## Configuration status

`configs/indicators.yaml` was imported because it is a meaningful source artifact. `configs/regions.yaml` and `configs/thresholds.yaml` are empty in the source workspace. They are retained unchanged and are not evidence of an executable configuration system.
