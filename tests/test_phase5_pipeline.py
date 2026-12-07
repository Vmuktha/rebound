import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from rebound.pipeline.phase5 import (
    PipelineContractError,
    align_basin,
    apply_corrected_event_boundaries,
    run_phase5_layer0,
)


class Phase5PipelineTests(unittest.TestCase):
    def _write_export(self, root: Path, basin: str, suffix: str, indicator: str, rows: list[dict]) -> None:
        path = root / basin / f"{basin}_monthly_{suffix}_grid_canonical.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(path, index=False)

    def _rows(self, indicator: str, *, omit_final: bool = False) -> list[dict]:
        rows = []
        for year, value in ((2019, 1.0), (2020, 2.0), (2021, 3.0)):
            if omit_final and year == 2021:
                continue
            rows.append({"date": f"{year}-01-01", "lat": 10.0, "lon": 20.0, "grid_id": "10_20", indicator: value})
        return rows

    def _config(self, root: Path, input_root: Path) -> Path:
        config = {
            "run_id": "test-phase5", "input_root": str(input_root), "basins": ["mahanadi"],
            "indicators": ["rainfall", "ndvi", "lst", "soil_moisture"], "key_columns": ["basin", "grid_id", "date"],
            "layer0": {"directions": {"rainfall": -1, "ndvi": -1, "lst": 1, "soil_moisture": -1}, "stress_threshold": 1.0},
            "events": {"stress_offset_months": 5, "recovery_window_months": 6}, "seed": 42,
            "blocked_layers": ["layer1_recovery"],
        }
        path = root / "phase5.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        return path

    def test_alignment_preserves_union_and_reports_incomplete_case(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_root = root / "canonical"
            for suffix, indicator in (("chirps", "rainfall"), ("ndvi", "ndvi"), ("lst", "lst"), ("soil_moisture", "soil_moisture")):
                self._write_export(input_root, "mahanadi", suffix, indicator, self._rows(indicator, omit_final=indicator == "lst"))
            aligned, coverage, _ = align_basin(input_root, "mahanadi", ["rainfall", "ndvi", "lst", "soil_moisture"])
            self.assertEqual(len(aligned), 3)
            self.assertEqual(int(aligned["complete_case"].sum()), 2)
            self.assertEqual(int(coverage.loc[0, "lst_missing"]), 1)

    def test_conflicting_coordinates_fail_before_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_root = root / "canonical"
            for suffix, indicator in (("chirps", "rainfall"), ("ndvi", "ndvi"), ("lst", "lst"), ("soil_moisture", "soil_moisture")):
                rows = self._rows(indicator)
                if indicator == "lst":
                    rows[0]["lat"] = 99.0
                self._write_export(input_root, "mahanadi", suffix, indicator, rows)
            with self.assertRaises(PipelineContractError):
                align_basin(input_root, "mahanadi", ["rainfall", "ndvi", "lst", "soil_moisture"])

    def test_layer0_run_writes_versioned_manifest_and_blocks_downstream(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_root = root / "canonical"
            for suffix, indicator in (("chirps", "rainfall"), ("ndvi", "ndvi"), ("lst", "lst"), ("soil_moisture", "soil_moisture")):
                self._write_export(input_root, "mahanadi", suffix, indicator, self._rows(indicator))
            config = self._config(root, input_root)
            output = root / "output"
            result = run_phase5_layer0(config_path=config, output_dir=output)
            self.assertEqual(result["status"], "partial-success-layer0-only")
            self.assertTrue((output / "run_manifest.json").is_file())
            self.assertTrue((output / "mahanadi" / "layer0_stress_events.csv").is_file())
            self.assertEqual(result["basins"][0]["complete_case_rows"], 3)
            with self.assertRaises(FileExistsError):
                run_phase5_layer0(config_path=config, output_dir=output)

    def test_event_boundaries_require_calendar_consecutiveness(self):
        frame = pd.DataFrame(
            {
                "grid_id": ["g"] * 8,
                "date": pd.to_datetime([
                    "2020-01-01", "2020-02-01", "2020-03-01", "2020-04-01",
                    "2020-05-01", "2020-06-01", "2020-07-01", "2020-09-01",
                ]),
                "stress_state": [1, 0, 0, 0, 0, 0, 0, 0],
            }
        )
        result = apply_corrected_event_boundaries(frame, offset_months=5, recovery_months=6)
        self.assertEqual(result.loc[5, "stress_end"], 1)
        self.assertEqual(result.loc[6, "recovery_window"], 1)
        self.assertEqual(result.loc[7, "recovery_window"], 0)


if __name__ == "__main__":
    unittest.main()
