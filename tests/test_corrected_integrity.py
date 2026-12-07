import unittest

import numpy as np
import pandas as pd

from rebound.corrected.afri import calculate_afri, cluster_elasticity, require_independent_afri_evaluation
from rebound.corrected.curvature import (
    conditional_surface,
    deterministic_regressor,
    high_risk_curvature,
    surface_derivatives,
    validate_curvature_contract,
)
from rebound.corrected.data_contracts import reconcile_basins, require_unique_grid_records
from rebound.corrected.intervention import apply_bounded_shift, illustrative_escape_rate
from rebound.corrected.lineage import LineageError
from rebound.corrected.ml import evaluate_basin_holdout, leave_one_basin_out
from rebound.corrected.stability import perturbation_stability


class CorrectedIntegrityTests(unittest.TestCase):
    def test_lineage_guards_reject_direct_and_derived_target_leakage(self):
        lineage = {
            "srri_pct": ("rdi_ndvi_pct", "rdi_lst_pct", "rdi_sm_pct"),
            "rdi_ndvi_pct": ("rdi_ndvi_pct",),
            "failure_frequency_pct": ("failure_raw",),
        }
        with self.assertRaises(LineageError):
            validate_curvature_contract(["rdi_ndvi_pct"], "srri_pct", lineage)
        validate_curvature_contract(["failure_frequency_pct"], "srri_pct", lineage)

    def test_spacing_aware_derivatives_recover_quadratic_curvature(self):
        x = np.linspace(0.0, 2.0, 11)
        y = np.linspace(0.0, 4.0, 17)
        xx, yy = np.meshgrid(x, y, indexing="ij")
        surface = xx**2 + yy**2
        _, _, dxx, dyy, dxy = surface_derivatives(surface, x, y)
        self.assertAlmostEqual(dxx[5, 8], 2.0, places=10)
        self.assertAlmostEqual(dyy[5, 8], 2.0, places=10)
        self.assertAlmostEqual(dxy[5, 8], 0.0, places=10)

    def test_high_risk_mask_uses_probability_not_coordinate_quadrant(self):
        x = np.linspace(0.0, 1.0, 5)
        y = np.linspace(0.0, 1.0, 5)
        xx, yy = np.meshgrid(x, y, indexing="ij")
        risk = np.zeros((5, 5))
        risk[1, 3] = 0.95
        result = high_risk_curvature(xx**2 + yy**2, risk, x, y)
        self.assertEqual(result["high_risk_cells"], 1)
        self.assertAlmostEqual(result["curvature_strength"], 4.0, places=10)
        self.assertAlmostEqual(result["interaction_strength"], 0.0, places=10)

    def test_deterministic_model_and_conditional_surface_require_reference_profile(self):
        frame = pd.DataFrame({"x": [0, 0, 1, 1], "y": [0, 1, 0, 1], "z": [0, 1, 1, 2]})
        first = deterministic_regressor(17, n_estimators=20, max_depth=3).fit(frame[["x", "y"]], frame["z"])
        second = deterministic_regressor(17, n_estimators=20, max_depth=3).fit(frame[["x", "y"]], frame["z"])
        np.testing.assert_allclose(first.predict(frame[["x", "y"]]), second.predict(frame[["x", "y"]]))
        surface = conditional_surface(first, ["x", "y"], "x", "y", np.array([0.0, 1.0]), np.array([0.0, 1.0]), {})
        self.assertEqual(surface.shape, (2, 2))

    def test_afri_requires_clusters_and_refuses_dependent_auc_claims(self):
        frame = pd.DataFrame(
            {
                "cluster": [0, 0, 1],
                "event": [0, 1, 1],
                "rdi_ndvi": [1.0, 2.0, 3.0],
                "rdi_lst": [1.0, 2.0, 3.0],
                "rdi_sm": [1.0, 2.0, 3.0],
            }
        )
        elasticity = cluster_elasticity(frame, cluster_column="cluster", event_column="event")
        self.assertEqual(elasticity.tolist(), [0.5, 0.5, 1.0])
        self.assertEqual(calculate_afri(frame, 2.0, elasticity).tolist(), [1.0, 2.0, 6.0])
        with self.assertRaises(ValueError):
            cluster_elasticity(frame.drop(columns="cluster"), cluster_column="cluster", event_column="event")
        with self.assertRaises(LineageError):
            require_independent_afri_evaluation(("rdi_ndvi",), ("rdi_ndvi", "outcome"))

    def test_basin_holdout_is_disjoint_and_deterministic(self):
        frame = pd.DataFrame(
            {
                "basin": ["a"] * 6 + ["b"] * 6,
                "feature": [0, 1, 0, 1, 0, 1] * 2,
                "outcome": [0, 1, 0, 1, 0, 1] * 2,
            }
        )
        train, test = leave_one_basin_out(frame, "b")
        self.assertTrue(set(train.index).isdisjoint(set(test.index)))
        lineage = {"feature": ("sensor_raw",), "outcome": ("field_outcome",)}
        first = evaluate_basin_holdout(
            frame, test_basin="b", features=["feature"], target="outcome", lineage=lineage,
            seed=23, n_estimators=20, max_depth=3,
        )
        second = evaluate_basin_holdout(
            frame, test_basin="b", features=["feature"], target="outcome", lineage=lineage,
            seed=23, n_estimators=20, max_depth=3,
        )
        self.assertEqual(first, second)
        self.assertEqual(set(first), {"test_basin", "auc", "train_rows", "test_rows"})

    def test_basin_reconciliation_and_duplicate_grid_rejection(self):
        frame = pd.DataFrame({"basin": ["narmada", "mahanadi"], "grid_id": [1, 2]})
        status = reconcile_basins(frame)
        self.assertEqual(status["present"], ["mahanadi", "narmada"])
        self.assertIn("kaveri", status["missing"])
        require_unique_grid_records(frame)
        with self.assertRaises(ValueError):
            require_unique_grid_records(pd.concat([frame, frame.iloc[[0]]], ignore_index=True))

    def test_stability_is_seeded_and_uses_equivalent_label_function(self):
        frame = pd.DataFrame({"score": [0.1, 0.4, 0.6, 0.9]})
        label = lambda data: (data["score"] >= 0.5).astype(int)
        first = perturbation_stability(
            frame, feature_columns=["score"], label_function=label, seed=7, repeats=25, noise_std=0.1
        )
        second = perturbation_stability(
            frame, feature_columns=["score"], label_function=label, seed=7, repeats=25, noise_std=0.1
        )
        self.assertEqual(first, second)
        self.assertEqual(set(first), {"seed", "repeats", "sss_mean", "sss_ci_lower", "sss_ci_upper"})
        self.assertLessEqual(first["sss_ci_lower"], first["sss_mean"])
        self.assertLessEqual(first["sss_mean"], first["sss_ci_upper"])

    def test_intervention_utility_is_bounded_and_explicitly_noncausal(self):
        frame = pd.DataFrame({"rdi": [0.05, 0.8], "other": [0.2, 0.9]})
        shifted = apply_bounded_shift(frame, columns=["rdi"], shift=0.1)
        self.assertEqual(shifted["rdi"].tolist(), [0.0, 0.7000000000000001])
        self.assertEqual(frame["rdi"].tolist(), [0.05, 0.8])
        result = illustrative_escape_rate([0.8, 0.6, 0.9], [0.6, 0.6, 0.8], threshold=0.7)
        self.assertEqual(result["high_risk_count"], 2)
        self.assertEqual(result["escape_rate"], 0.5)
        self.assertIn("not a causal", result["interpretation"])


if __name__ == "__main__":
    unittest.main()
