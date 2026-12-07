import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from rebound.pipeline.reporting import summarize_layer0_runs


class Phase5ReportingTests(unittest.TestCase):
    def test_summary_reads_completed_manifest_and_writes_traceable_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            events = root / "mahanadi-layer0" / "mahanadi" / "layer0_stress_events.csv"
            events.parent.mkdir(parents=True)
            pd.DataFrame({"stress_state": [0, 1], "stress_start": [0, 1], "stress_end": [0, 0], "recovery_window": [0, 0]}).to_csv(events, index=False)
            manifest = events.parents[1] / "run_manifest.json"
            manifest.write_text(json.dumps({"status": "partial-success-layer0-only", "basins": [{"basin": "mahanadi", "union_rows": 2, "complete_case_rows": 2, "incomplete_rows": 0, "grid_ids": 1, "events_path": "mahanadi/layer0_stress_events.csv"}]}), encoding="utf-8")
            output = root / "summary"
            result = summarize_layer0_runs(root, output, [manifest])
            self.assertEqual(result["basins"], ["mahanadi"])
            self.assertTrue((output / "six_basin_layer0_summary.csv").is_file())
            self.assertTrue((output / "six_basin_layer0_stress_fraction.png").is_file())


if __name__ == "__main__":
    unittest.main()
