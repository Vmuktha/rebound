# REBOUND: A Recovery-Driven Framework for Ecological Fragility Analysis in Multi-Indicator Drought Systems

REBOUND is research software for examining drought stress as a recovery problem rather than only a drought-detection problem. Conventional drought monitoring commonly identifies anomalous rainfall, vegetation, temperature, or soil moisture. REBOUND is designed to retain the spatial and temporal structure needed to ask a stricter question: after stress, does an ecosystem return to an expected seasonal state, and how should any failure to do so be characterized?

This public repository is deliberately conservative. It provides a verified six-basin ingestion and Layer 0 stress pipeline, the historical implementation evidence needed to examine the broader research framework, compact historical result summaries, and explicit guards against unsupported downstream claims.

> **Status:** The verified implementation currently reaches canonical data ingestion, four-indicator alignment, seasonal normalization, Composite Stress Index (CSI), and stress-event boundaries. It does **not** reproduce or validate the complete paper methodology, including RDI, SRRI, curvature, AFRI, predictive validation, structural stability, or intervention results.

## Research record

The supplied paper record identifies the work as:

> Anumala, Vimukthanjani; Konagalla, Rishika; Veeramachaneni, Jasmitha; and Devarakonda, Nandini. *REBOUND: A Recovery-Driven Framework for Ecological Fragility Analysis in Multi-Indicator Drought Systems.* Department of Information Technology, Vasavi College of Engineering, Hyderabad, India. Supplied manuscript PDF.

The supplied PDF does not state a publication venue, year, DOI, volume, issue, or page range. Those fields are intentionally omitted here rather than inferred from file metadata. The paper describes recovery envelopes, Recovery Debt Index (RDI), System Recovery Risk Index (SRRI), and Amplified Fragility Response Index (AFRI); this repository preserves those descriptions and historical code as evidence, not as fully reproduced results.

## Study system and data provenance

The current verified pipeline covers six Indian river basins:

- Narmada
- Mahanadi
- Sabarmati
- Godavari
- Krishna
- Kaveri

The external data release consists of monthly Google Earth Engine polygon-grid exports for four indicators: CHIRPS/rainfall, NDVI, land-surface temperature (LST), and soil moisture. The project does not redistribute raw data, processed data, satellite products, or NetCDF inputs. Data licences, units, and redistribution permissions must be verified with the data providers before any public data release.

The machine-readable input contract is [data/contracts/gee_monthly_grid_v1.json](data/contracts/gee_monthly_grid_v1.json). The inventory manifest retains source checksums and quality statistics while using the portable `$REBOUND_RAW_ROOT` placeholder rather than a local machine path: [data/manifests/raw_gee_inventory_v1.json](data/manifests/raw_gee_inventory_v1.json).

## Methodology tracks

REBOUND has three deliberately separate tracks.

| Track | What it means | Current status |
| --- | --- | --- |
| Published paper | Historical paper definitions and reported values | Preserved as evidence; not independently revalidated here. |
| Faithful reproduction | A future pinned reconstruction of the paper’s original workflow | Not yet complete; historical implementation conflicts remain documented. |
| Corrected research | A future leakage-controlled, independently evaluated implementation | Layer 0 is verified; Layer 1 and all downstream scientific layers remain blocked pending approvals. |

The key decision and provenance records are [docs/SCIENTIFIC_DECISION_RECORDS.md](docs/SCIENTIFIC_DECISION_RECORDS.md), [docs/ANALYTICAL_TRACEABILITY.md](docs/ANALYTICAL_TRACEABILITY.md), and [docs/RECOVERY_ENGINE_PROVENANCE.md](docs/RECOVERY_ENGINE_PROVENANCE.md).

## Architecture

```text
External monthly GEE CSV exports
       |
       v
Chunked schema validation + SHA-256 manifest
       |
       v
Canonical per-indicator tables: date, lat, lon, grid_id, value
       |
       v
Four-indicator outer alignment on (basin, grid_id, date)
       |
       +--> missingness and coverage reports
       |
       v
Layer 0: seasonal z-scores -> directional alignment -> CSI > 1.0
       |
       v
Calendar-consecutive stress offset and recovery-window flags
       |
       +--> verified Phase 5 Layer 0 summaries and dashboard page
       |
       X--> Layer 1/RDI/SRRI/curvature/AFRI/validation remain unavailable
```

## Verified Layer 0 methodology

For each basin/grid/calendar-month, the verified corrected runner calculates a seasonal z-score for each available complete-case observation. Lower rainfall, NDVI, and soil moisture are aligned as greater stress; higher LST is aligned as greater stress. CSI is the arithmetic mean of the four aligned z-scores, and a grid-month is classified as stressed only when `CSI > 1.0`.

The runner outer-aligns all indicators on `(basin, grid_id, date)`; it never performs a positional join or imputes missing data. CSI is calculated only for complete four-indicator rows, while all incomplete rows remain in the alignment audit. The corrected event implementation resets a “consecutive month” sequence when a calendar month lacks a complete observation. This is documented as SD-008 and is separate from the unmodified historical event code.

## Verified six-basin output

The selected corrected run is summarized in [results/corrected/phase5-v1/consolidated-layer0-selected/six_basin_layer0_summary.csv](results/corrected/phase5-v1/consolidated-layer0-selected/six_basin_layer0_summary.csv). Its manifest records selected source manifests, output checksums, and unavailable downstream metrics.

| Basin | Complete four-indicator observations | Incomplete observations | CSI stress fraction |
| --- | ---: | ---: | ---: |
| Godavari | 323,336 | 8,824 | 6.40% |
| Kaveri | 810,229 | 20,891 | 6.94% |
| Krishna | 580,663 | 21,257 | 5.99% |
| Mahanadi | 249,798 | 14,682 | 9.04% |
| Narmada | 1,046,097 | 44,463 | 5.98% |
| Sabarmati | 377,031 | 14,409 | 7.56% |

These are experimental corrected Layer 0 outputs, not measurements of ecological recovery or substitutes for the published RDI/SRRI/AFRI results.

## Installation and environment

Python 3.10 through 3.12 is supported. The tested host used Python 3.10.14. Core dependencies are declared in [pyproject.toml](pyproject.toml): NumPy, pandas, scikit-learn, SciPy, Matplotlib, Streamlit, Plotly, and xarray. The optional `spi` extra adds Dask and an xarray NetCDF backend; the `dev` extra adds pytest.

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd rebound-public
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install '.[spi,dev]'
```

No dependency installation is required merely to inspect the source or manifests.

## Reproducible commands

Set the raw-data root outside the repository. Do not place source data under Git control.

```bash
export REBOUND_RAW_ROOT=/path/to/rebound-gee-exports
```

Inspect one export without modifying it:

```bash
python -m rebound.ingestion.cli inspect \
  --input "$REBOUND_RAW_ROOT/mahanadi/mahanadi_monthly_ndvi_grid.csv" \
  --manifest results/corrected/inspection-mahanadi-ndvi.json
```

Ingest all six basins into a new, non-overwriting run directory:

```bash
python -m rebound.ingestion.cli ingest-all \
  --raw-root "$REBOUND_RAW_ROOT" \
  --output-dir results/corrected/<NEW_INGESTION_RUN> \
  --manifest results/corrected/<NEW_INGESTION_RUN>/run_manifest.json
```

Run the supported Layer 0 pipeline only after placing canonical inputs at the root configured in [configs/phase5_v1.json](configs/phase5_v1.json):

```bash
python -m rebound.pipeline.cli phase5-layer0 \
  --config configs/phase5_v1.json \
  --output-dir results/corrected/<NEW_LAYER0_RUN> \
  --basin mahanadi
```

The pipeline refuses to reuse an output directory. It writes a manifest containing input hashes, configuration hash, row counts, output hashes, package versions, seed, and blocked-layer status.

Run the synthetic test suite:

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v
```

Launch the dashboard:

```bash
streamlit run app/rebound_app.py
```

The root page disables historical dashboard calculations. Use the **Corrected Phase5** page in the Streamlit sidebar to view only traceable Layer 0 output.

## Reproducibility, results, and data policy

- `results/published/` contains compact historical summaries only; their presence does not validate the associated methods.
- `results/corrected/` holds local generated results and is ignored by Git, except for its explanatory README.
- Every real-data run must use a new directory and retain a run manifest.
- [docs/RAW_DATA_PIPELINE.md](docs/RAW_DATA_PIPELINE.md) describes ingestion, canonical keys, historical preprocessing compatibility, and the raw-to-output dependency map.
- [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) defines the minimum run record.

## Current limitations and planned work

The following work is intentionally not represented as validated:

- selection of a canonical Layer 1 recovery envelope, RDI reset rule, and failure-state definitions;
- SRRI aggregation and grid-to-basin policy;
- leakage-free curvature and high-risk probability modeling;
- cluster-provenance-based AFRI and independent outcome validation;
- temporal and basin-held-out validation with independent labels;
- deterministic stability experiments with an approved perturbation model;
- explicitly noncausal intervention scenarios, or any causal intervention analysis;
- SPI validation and publication-grade downstream figures.

The code contains historical scripts for these layers so they can be audited, not so that their outputs are silently reused. See [docs/PHASE5_EXECUTION.md](docs/PHASE5_EXECUTION.md) for the current execution boundary.

## Licence, citation, and contribution policy

No software licence or data redistribution permission has been supplied. Do not assume permission to redistribute the raw data, derived outputs, figures, or the paper PDF. Add a `LICENSE`, software citation file, and data-access statement only after the researchers provide approved terms.

Contributions should preserve the paper/reproduction/corrected-research separation, add deterministic tests, use new non-overwriting output directories, and update a decision record whenever a scientific definition changes.
