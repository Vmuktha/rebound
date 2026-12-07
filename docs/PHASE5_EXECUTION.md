# Phase 5 execution status

## Supported real-data path

Phase 5 ran the verified canonical Phase 4 exports through the following corrected, versioned path for all six basins:

1. outer alignment by `(basin, grid_id, date)`;
2. preservation and reporting of every incomplete row;
3. per-grid, calendar-month seasonal z-scores for each indicator;
4. documented stress directionality and `CSI > 1.0` classification;
5. calendar-consecutive five-month stress offset and six-month recovery-window flags.

The selected consolidated artifact is `results/corrected/phase5-v1/consolidated-layer0-selected/`. It lists every selected source manifest, input hashes, output hashes, configuration hash, package versions, and seed.

## Deliberately unavailable downstream layers

Layer 1 recovery/RDI/failure, SRRI, curvature, AFRI, predictive validation, SPI validation, stability, and intervention were not run. This is an explicit scientific boundary rather than a software failure. The repository has no approved canonical recovery logic, independent outcome target, cluster provenance, label/noise model, or intervention estimand. Generating values for these layers would violate the decision records.

## Event continuity correction

The corrected event stage resets a consecutive-month sequence when a calendar month lacks a complete four-indicator observation. This implements the paper's word “consecutive” transparently and prevents missing observations from being treated as adjacent months. The historical evidence track is unmodified. See SD-008 in `docs/SCIENTIFIC_DECISION_RECORDS.md`.

## Figures

The generated six-basin figure reports only the Layer 0 stress fraction among complete four-indicator observations. It names the source/configuration in the caption. Recovery, RDI/SRRI, curvature, AFRI, SPI, stability, and intervention figures are unavailable until their required scientific definitions and inputs are approved.
