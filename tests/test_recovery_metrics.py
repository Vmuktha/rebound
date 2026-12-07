import unittest

import pandas as pd

from layer0_stress.offset.stress_offset import (
    define_recovery_window,
    detect_stress_events,
    detect_stress_offset,
)
from layer1_recovery.debt.recovery_debt_index import (
    MAX_RDI,
    compute_recovery_debt,
)
from layer1_recovery.metrics import aggregate_srri
from layer1_recovery.rrm.recovery_reference_model import compute_recovery_baseline


class RecoveryMetricTests(unittest.TestCase):
    def test_baseline_uses_only_stable_non_recovery_observations(self):
        stable = pd.DataFrame(
            {
                "date": pd.date_range("2010-01-01", periods=8, freq="12MS"),
                "value": list(range(1, 9)),
                "stress_state": [0] * 8,
                "recovery_window": [0] * 8,
            }
        )
        excluded = pd.DataFrame(
            {
                "date": pd.to_datetime(["2018-01-01", "2019-01-01"]),
                "value": [1000.0, -1000.0],
                "stress_state": [1, 0],
                "recovery_window": [0, 1],
            }
        )
        baseline = compute_recovery_baseline(pd.concat([stable, excluded], ignore_index=True))
        self.assertEqual(set(baseline), {1})
        self.assertEqual(baseline[1]["median"], 4.5)
        self.assertEqual(baseline[1]["iqr"], 3.5)

    def test_five_nonstress_months_define_offset_and_window_starts_after_offset(self):
        frame = pd.DataFrame(
            {
                "date": pd.date_range("2020-01-01", periods=13, freq="MS"),
                "stress_state": [1] + [0] * 12,
            }
        )
        result = define_recovery_window(detect_stress_offset(detect_stress_events(frame)))
        self.assertEqual(result.loc[0, "stress_start"], 1)
        self.assertEqual(result.loc[5, "stress_end"], 1)
        self.assertEqual(result.loc[5, "recovery_window"], 0)
        self.assertEqual(result.loc[6:11, "recovery_window"].tolist(), [1] * 6)
        self.assertEqual(result.loc[12, "recovery_window"], 0)

    def test_recovery_debt_accumulates_only_in_window_and_saturates(self):
        baseline = {1: {"low": 0.0, "high": 1.0}}
        frame = pd.DataFrame(
            {
                "date": pd.to_datetime(["2020-01-01", "2021-01-01", "2022-01-01"]),
                "value": [-2.0, -200.0, -5.0],
                "recovery_window": [1, 1, 0],
            }
        )
        result = compute_recovery_debt(frame, baseline)
        self.assertEqual(result["instantaneous_debt"].tolist(), [2.0, MAX_RDI, 0.0])
        self.assertEqual(result["recovery_debt_index"].tolist(), [2.0, MAX_RDI, 0.0])

    def test_srri_is_unweighted_three_indicator_mean_and_preserves_missingness(self):
        frame = pd.DataFrame(
            {"rdi_ndvi": [3.0, 3.0], "rdi_lst": [6.0, None], "rdi_sm": [0.0, 3.0]}
        )
        result = aggregate_srri(frame)
        self.assertEqual(result.iloc[0], 3.0)
        self.assertTrue(pd.isna(result.iloc[1]))


if __name__ == "__main__":
    unittest.main()
