import unittest

import pandas as pd

from layer0_stress.grid.stress_metrics import (
    align_indicator_zscore,
    classify_stress,
    compute_zscore,
)


class StressMetricTests(unittest.TestCase):
    def test_seasonal_normalization_is_per_grid_and_month(self):
        frame = pd.DataFrame(
            {
                "date": pd.to_datetime(["2020-01-01", "2021-01-01", "2020-02-01"]),
                "lat": [10, 10, 10],
                "lon": [20, 20, 20],
                "value": [1.0, 3.0, 100.0],
            }
        )
        result = compute_zscore(frame)
        self.assertAlmostEqual(result.loc[0, "z"], -0.707106, places=5)
        self.assertAlmostEqual(result.loc[1, "z"], 0.707106, places=5)
        self.assertTrue(pd.isna(result.loc[2, "z"]))

    def test_directional_alignment_makes_high_values_adverse(self):
        z = pd.Series([-2.0, 0.0, 3.0])
        self.assertEqual(align_indicator_zscore(z, "rainfall").tolist(), [2.0, 0.0, -3.0])
        self.assertEqual(align_indicator_zscore(z, "ndvi").tolist(), [2.0, 0.0, -3.0])
        self.assertEqual(align_indicator_zscore(z, "soil_moisture").tolist(), [2.0, 0.0, -3.0])
        self.assertEqual(align_indicator_zscore(z, "lst").tolist(), [-2.0, 0.0, 3.0])

    def test_stress_threshold_is_strictly_greater_than_one(self):
        result = classify_stress(pd.Series([0.999, 1.0, 1.001]))
        self.assertEqual(result.tolist(), [0, 0, 1])


if __name__ == "__main__":
    unittest.main()
