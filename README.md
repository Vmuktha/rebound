# REBOUND
### A Recovery-Driven Framework for Ecological Fragility Analysis in Multi-Indicator Drought Systems

REBOUND is a research framework for investigating ecological drought through the combined analysis of environmental stress, ecosystem recovery, and long-term fragility.

Conventional drought assessment often focuses on the identification and intensity of environmental stress. REBOUND extends this perspective by examining how ecosystems respond after stress events, whether they return to expected seasonal conditions, and how persistent recovery deficits may contribute to ecological vulnerability.

The framework integrates multi-indicator remote sensing observations, recovery-oriented analysis, and computational modelling to investigate ecological responses across river basins.

## Research overview

The study investigates six major Indian river basins:

- Godavari
- Kaveri
- Krishna
- Mahanadi
- Narmada
- Sabarmati

Four environmental indicators are incorporated:

| Indicator | Environmental dimension |
|---|---|
| CHIRPS precipitation | Rainfall variability |
| NDVI | Vegetation condition |
| Land Surface Temperature (LST) | Surface thermal response |
| Soil moisture | Water availability |

The study uses monthly Google Earth Engine polygon-grid observations covering January 2001 to December 2020.

## Methodological framework

REBOUND follows a recovery-driven analytical framework comprising:

**1. Multi-indicator stress characterization**

Environmental indicators are seasonally normalized and directionally aligned to characterize spatial and temporal drought stress. A Composite Stress Index (CSI) is used to identify stressed grid-month observations.

**2. Recovery characterization**

Post-stress environmental behaviour is examined relative to expected seasonal conditions. Recovery reference modelling provides the basis for investigating incomplete or delayed recovery.

**3. Recovery debt and systemic risk**

Recovery-oriented metrics are designed to characterize accumulated recovery deficits and their implications for systemic ecological risk.

**4. Ecological fragility analysis**

The broader framework investigates nonlinear responses, basin-level fragility patterns, and differences in ecological resilience across study regions.

**5. Validation and robustness**

Cross-basin comparisons, external drought indicators, predictive evaluation, and stability experiments are used in the research framework to examine the reliability of the resulting analyses.

## Research contributions

The project explores several research directions:

- A recovery-centric perspective on multi-indicator drought assessment.
- Integration of rainfall, vegetation, surface temperature, and soil moisture observations.
- Spatially explicit analysis across six river basins.
- Characterization of recovery behaviour beyond conventional stress detection.
- Investigation of accumulated recovery deficits and ecological fragility.
- Computational approaches for examining nonlinear and basin-dependent responses.

## Selected results

The current verified software pipeline processes the four environmental indicators across all six basins and produces corrected Layer 0 stress-analysis outputs.

| Basin | Complete observations | Stress fraction |
|---|---:|---:|
| Godavari | 323,336 | 6.40% |
| Kaveri | 810,229 | 6.94% |
| Krishna | 580,663 | 5.99% |
| Mahanadi | 249,798 | 9.04% |
| Narmada | 1,046,097 | 5.98% |
| Sabarmati | 377,031 | 7.56% |

These values represent the corrected Layer 0 stress-classification experiment. They are not estimates of recovery rates or independent validation of downstream fragility metrics.

The corresponding summary, manifest, and visualization are available in [`results/corrected/phase5-v1/consolidated-layer0-selected/`](results/corrected/phase5-v1/consolidated-layer0-selected/).

## Software architecture

The repository is organized into the following components:

| Component | Purpose |
|---|---|
| `rebound/` | Data ingestion, pipeline orchestration, reporting, and integrity utilities |
| `layer0_stress/` | Multi-indicator stress characterization |
| `layer1_recovery/` | Recovery-related analytical components |
| `analysis/` | Fragility, validation, modelling, and visualization scripts |
| `experiments/` | Experimental workflows |
| `app/` | Interactive Streamlit dashboard |
| `configs/` | Indicator and pipeline configurations |
| `data/` | Data contracts and provenance manifests |
| `results/` | Selected research outputs and historical summaries |
| `tests/` | Automated tests |
| `docs/` | Technical and reproducibility documentation |

## Installation

**Requirements:** Python 3.10–3.12

Clone the repository and install the dependencies:

```bash
git clone https://github.com/Vmuktha/rebound.git
cd rebound

python -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

For optional SPI-related workflows:

```bash
python -m pip install -e ".[spi,dev]"
```

## Running the pipeline

Set the location of the source Google Earth Engine exports:

```bash
export REBOUND_RAW_ROOT=/path/to/rebound-gee-exports
```

### Inspect an input file

```bash
python -m rebound.ingestion.cli inspect \
  --input "$REBOUND_RAW_ROOT/mahanadi/mahanadi_monthly_ndvi_grid.csv" \
  --manifest results/corrected/inspection-mahanadi-ndvi.json
```

### Run data ingestion

```bash
python -m rebound.ingestion.cli ingest-all \
  --raw-root "$REBOUND_RAW_ROOT" \
  --output-dir results/corrected/<NEW_INGESTION_RUN> \
  --manifest results/corrected/<NEW_INGESTION_RUN>/run_manifest.json
```

### Run the corrected Layer 0 pipeline

```bash
python -m rebound.pipeline.cli phase5-layer0 \
  --config configs/phase5_v1.json \
  --output-dir results/corrected/<NEW_LAYER0_RUN> \
  --basin mahanadi
```

Each execution records provenance information, including input and output checksums, configuration details, and software versions. Use a new output directory for every run.

## Recovery Memory extension

The `feature/recovery-memory-release` bundle adds the Recovery Memory &
Twin-Drought extension: a reproducible analysis of whether the recovery outcome
of the immediately preceding drought is associated with recovery from the next
drought, on the same grid and across matched grids.

The extension reconstructs **102,294** grid events, of which **13,123** are
eligible (2,103 D1 prior non-recovery events and 11,020 D0 prior recovery
events). It forms **363** within-grid and **2,031** between-grid matched pairs
under a 0.25 SD severity caliper.

Verified associational estimates for NDVI recovery completion:

| Comparison | Risk difference | 95% CI |
|---|---:|---:|
| Within-grid | **+0.2231** | 0.1621, 0.2841 |
| Between-grid | **−0.0266** | −0.0497, −0.0005 |
| Preferred all-pairs | **+0.0034** | −0.0221, 0.0290 |

These are observational associations, not causal effects. The within-grid
result is estimated on a selected, unbalanced sample; the between-grid result
compares different locations; the all-pairs set mixes both designs.

Full design, provenance, limitations and reproduction instructions:
[`docs/RECOVERY_MEMORY.md`](docs/RECOVERY_MEMORY.md).

Large Layer 0/Layer 1/Stage 3 inputs are distributed outside ordinary Git
history. Verify a repository that already contains the five feasibility
documents with:

```bash
python scripts/verify_recovery_memory_inputs.py \
  --root . \
  --manifest docs/recovery_memory_inputs_manifest.json
```

Verify the external bundle from its root with:

```bash
python verify_recovery_memory_inputs.py \
  --root . \
  --manifest external_inputs_manifest.json

shasum -a 256 -c SHA256SUMS
```

Run the extension into fresh scratch directories (the archived bundles are never
overwritten):

```bash
python -m rebound.research_extensions.recovery_memory.release_cli v1 \
  --output-dir results/research_extensions/recovery_memory/_scratch/v1

python -m rebound.research_extensions.recovery_memory.release_cli v1.1 \
  --v1-dir results/research_extensions/recovery_memory/implementation_v1 \
  --output-dir results/research_extensions/recovery_memory/_scratch/v1_1
```

## Tests and dashboard

Run the automated test suite:

```bash
python -m pytest -q
```

Launch the interactive dashboard:

```bash
streamlit run app/rebound_app.py
```

The **Corrected Phase5** dashboard page presents the traceable Layer 0 results.

## Reproducibility and data availability

The repository includes data contracts, source-inventory metadata, execution manifests, and documentation describing the processing workflow.

Raw Google Earth Engine exports and large intermediate datasets are not redistributed. Access and reuse remain subject to the original data providers' terms.

For additional implementation details, see:

- [Architecture](docs/ARCHITECTURE.md)
- [Raw data pipeline](docs/RAW_DATA_PIPELINE.md)
- [Reproducibility](docs/REPRODUCIBILITY.md)
- [Phase 5 execution](docs/PHASE5_EXECUTION.md)

## Implementation scope

The current verified software release covers data ingestion, four-indicator alignment, seasonal normalization, composite stress classification, stress-event processing, and reporting.

Further work is ongoing on recovery metrics, ecological fragility modelling, independent validation, structural stability, and intervention analysis.

## Publication

**REBOUND: A Recovery-Driven Framework for Ecological Fragility Analysis in Multi-Indicator Drought Systems**

**Authors:** Vimukthanjani Anumala, Rishika Konagalla, Jasmitha Veeramachaneni, and Nandini Devarakonda.

**Affiliation:** Department of Information Technology, Vasavi College of Engineering, Hyderabad, India.

**Conference:** MIGARS 2026  
**Publication:** IEEE Xplore conference proceedings.

