# Raw-data ingestion and dependency map

## Raw export inventory

The source root is external to this repository and is configured as `$REBOUND_RAW_ROOT`. It contains four monthly Google Earth Engine polygon-grid CSV exports for each of Narmada, Mahanadi, Sabarmati, Godavari, Krishna, and Kaveri: CHIRPS/rainfall, NDVI, LST, and soil moisture. The complete chunked inventory, checksums, quality counts, coordinate ranges, and inferred types are in `data/manifests/raw_gee_inventory_v1.json`.

All exports use `system:index`, `date`, `mean`, indicator-specific value, and `.geo`. The value-specific column and `mean` agree whenever both are present. Export units are not documented in the CSVs and are therefore recorded as unverified. These are monthly polygon means from a GEE export, not pixel-level raw observations.

## Historical preprocessing behavior

`data/preprocessed/preprocess_grid_csv.py` accepts a manually selected basin, raw path, and indicator. It:

1. parses `.geo` JSON;
2. derives `lat` and `lon` as the arithmetic mean of the full first polygon ring, including its closing coordinate;
3. drops invalid coordinate rows;
4. sorts by date;
5. drops the indicator-specific duplicate field, renames `mean` to the indicator, and writes `date,lat,lon,<indicator>`.

No resampling, unit conversion, missing-value imputation, duplicate handling, or cross-indicator alignment is performed by that historical script.

## Canonical ingestion behavior

`rebound.ingestion.gee_csv` validates the raw contract before ingestion, streams input in chunks, hashes source/output files, records missingness, and detects duplicates on `(grid_id, date)`. It preserves raw files and projects `mean` to the indicator exactly as the historical script does. Its only added analytical field is `grid_id`, built from the historical geometry-reference latitude and longitude rounded to eight decimals.

The canonical output is a superset of the historical format:

```text
date,lat,lon,grid_id,<indicator>
```

Raw source order is retained by the chunked canonical writer. The historical script uses a global date sort, so row order may differ while key-aligned values remain identical. Downstream joins must use `date` and `grid_id`, never row position.

## Raw-to-output dependency map

```text
raw/<basin>/<basin>_monthly_{chirps,ndvi,lst,soil_moisture}_grid.csv
  -> canonical ingestion: date, lat, lon, grid_id, indicator
  -> four-indicator alignment on (date, grid_id)
  -> seasonal z-score and CSI: grid_stress.csv
  -> five-clear-month offset: grid_stress_full.csv
  -> indicator-specific RRM/RDI/failure: grid_recovery_full.csv
  -> grid aggregation and SRRI: all_basins_normalized_features.csv
```

The first two arrows are implemented and tested. The later arrows remain blocked pending approved Layer-1/recovery decisions and must write only to a new corrected-results run directory.

After review of the inventory and missing-data policy, the six-basin *ingestion* stage (not the scientific pipeline) can be launched with one non-overwriting command:

```bash
python -m rebound.ingestion.cli ingest-all \
  --raw-root "$REBOUND_RAW_ROOT" \
  --output-dir results/corrected/phase4-six-basin-ingestion-v1 \
  --manifest results/corrected/phase4-six-basin-ingestion-v1/run_manifest.json
```

The command refuses an existing output directory or manifest and stops before output creation if source duplicate, date, or geometry checks fail.

## Controlled pilot

`results/corrected/phase4-mahanadi-ndvi-pilot/` contains a one-file Mahanadi NDVI canonical projection. It has 264,480 rows, 1,102 canonical grid IDs, and no invalid date, geometry, or duplicate grid/date records. Its `date,lat,lon,ndvi` projection matches the original historical Mahanadi NDVI preprocessed content exactly after sorting by `(date,lat,lon)`; the canonical file adds `grid_id` and retains source row ordering.
