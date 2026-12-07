import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from rebound.ingestion.gee_csv import SchemaError, infer_basin_indicator, ingest_raw_csv, inspect_raw_csv


def polygon() -> str:
    return json.dumps(
        {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
        }
    )


class IngestionTests(unittest.TestCase):
    def _raw_path(self, root: Path, rows: list[dict]) -> Path:
        source = root / "mahanadi" / "mahanadi_monthly_ndvi_grid.csv"
        source.parent.mkdir()
        pd.DataFrame(rows).to_csv(source, index=False)
        return source

    def test_inventory_detects_duplicate_canonical_grid_dates(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self._raw_path(
                Path(directory),
                [
                    {"system:index": "a", "date": "2001-01-01", "mean": 0.2, "ndvi": 0.2, ".geo": polygon()},
                    {"system:index": "b", "date": "2001-01-01", "mean": 0.3, "ndvi": 0.3, ".geo": polygon()},
                ],
            )
            summary = inspect_raw_csv(source, chunksize=1)
            self.assertEqual(summary.rows, 2)
            self.assertEqual(summary.duplicate_grid_date_records, 1)
            self.assertEqual(summary.temporal_resolution, None)

    def test_chirps_filename_maps_to_rainfall(self):
        path = Path("/tmp") / "kaveri" / "kaveri_monthly_chirps_grid.csv"
        self.assertEqual(infer_basin_indicator(path), ("kaveri", "rainfall"))

    def test_ingestion_preserves_historical_projection_and_adds_grid_id(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self._raw_path(
                root,
                [
                    {"system:index": "a", "date": "2001-01-01", "mean": 0.2, "ndvi": 99.0, ".geo": polygon()},
                    {"system:index": "a", "date": "2001-02-01", "mean": 0.3, "ndvi": 98.0, ".geo": polygon()},
                ],
            )
            output = root / "pilot" / "mahanadi_ndvi.csv"
            result = ingest_raw_csv(source, output_path=output, chunksize=1)
            ingested = pd.read_csv(output)
            self.assertEqual(ingested.columns.tolist(), ["date", "lat", "lon", "grid_id", "ndvi"])
            self.assertEqual(ingested["ndvi"].tolist(), [0.2, 0.3])
            self.assertAlmostEqual(ingested.loc[0, "lat"], 0.4)
            self.assertEqual(ingested.loc[0, "grid_id"], "0.40000000_0.40000000")
            self.assertEqual(result["rows_written"], 2)

    def test_schema_changes_fail_before_output_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "mahanadi" / "mahanadi_monthly_ndvi_grid.csv"
            source.parent.mkdir()
            pd.DataFrame({"date": ["2001-01-01"], "mean": [0.2]}).to_csv(source, index=False)
            with self.assertRaises(SchemaError):
                ingest_raw_csv(source, output_path=root / "new" / "out.csv")
            self.assertFalse((root / "new").exists())


if __name__ == "__main__":
    unittest.main()
