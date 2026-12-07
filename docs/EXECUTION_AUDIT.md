# Execution audit

## Direct dependency inventory

The imported Python files directly import NumPy, pandas, scikit-learn, SciPy, Matplotlib, Streamlit, Plotly, and xarray. The NetCDF SPI workflow also needs Dask plus an xarray-compatible NetCDF backend at runtime. These dependencies are declared in `pyproject.toml`; none were installed or tested during repository setup.

## Data dependencies and path assumptions

- `analysis/core/build_normalized_grid_features.py` expects derived per-basin grid feature CSV files and writes an all-basin normalized feature table in the project root.
- Curvature, surface, AFRI, intervention, clustering, and stability scripts expect that all-basin table plus generated derivatives or summaries in root and `analysis/` locations.
- `analysis/build_spi_from_imd_clean.py` expects IMD NetCDF inputs through hard-coded local path assumptions and writes SPI products.
- `app/rebound_app.py` resolves most resources with `../` relative paths, so its behavior depends on the launch working directory and data located outside `app/`.
- `experiments/run_rebound_public_data.py` expects basin rainfall and NDVI data absent from this publication repository.
- `experiments/run_recovery_on_real_data.py` imports `layer1_recovery.recovery_engine`, which is not present, and expects an absent processed time-series file.
- `experiments/run_recovery_on_real_data.py` is a legacy, non-runnable caller. `docs/RECOVERY_ENGINE_PROVENANCE.md` records why no speculative compatibility engine has been added.

## Known non-runnable or inconsistent entry points

- `run.py` from the original workspace was not imported: it refers to a non-existent `compute_systemic_risk` import.
- `experiments/run_rebound_basin_recovery.py` is empty.
- `experiments/plot_layer0_stress.py` expects a `stress` column, while the grid output uses `stress_state`.

No analytical script was run for this audit, and no results were regenerated.

The available `rebound` command is planning-only; see `docs/EXECUTION_INTERFACE.md`. It validates paths and CSV headers but has no execution command and never writes a result or manifest.
