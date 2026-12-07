# Data requirements

No research data are included in this repository. The source workspace used raw satellite and climate inputs, preprocessed grid CSVs, processed basin time series, and IMD NetCDF inputs. These are intentionally excluded because their redistribution rights, provenance, and sizes have not been established for publication.

Expected locations in the historic scripts include `data/raw/`, `data/preprocessed/`, `data/processed/`, and IMD NetCDF paths. The exact filenames and schemas must be confirmed against an approved data release before any run. `data/preprocessed/preprocess_grid_csv.py` is retained as supporting code, not data.

Record each supplied dataset in `data/manifests/` before execution. Do not infer a licence or redistribution right from the presence of a file in the original working tree.

For the original GEE CSV exports, use the machine-readable contract at `data/contracts/gee_monthly_grid_v1.json` and the chunked ingestion interface:

```bash
python -m rebound.ingestion.cli inspect --input /path/to/export.csv --manifest /path/to/quality.json
python -m rebound.ingestion.cli ingest --input /path/to/export.csv --output results/corrected/new-run/file.csv --summary results/corrected/new-run/manifest.json
```

See `docs/RAW_DATA_PIPELINE.md` for the historical preprocessing compatibility rules and dependency map.
