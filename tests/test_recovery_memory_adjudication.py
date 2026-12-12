"""Focused tests for the implementation_v1_1 adjudication.

The tests read the generated v1.1 outputs and the frozen v1 inputs. They skip
when the adjudication pipeline has not been run, but never fabricate an
expected value: all expected counts are either frozen design constants or are
re-derived from the saved data.
"""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from rebound.research_extensions.recovery_memory.adjudication import config
from rebound.research_extensions.recovery_memory.adjudication.models import pair_fe_lpm

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "research_extensions" / "recovery_memory" / "implementation_v1_1"
V1 = ROOT / "results" / "research_extensions" / "recovery_memory" / "implementation_v1"
READY = (OUT / "models" / "summary.json").is_file() and (OUT / "within_grid_adjustment.csv").is_file()


def _out(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / name)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@unittest.skipUnless(READY, "v1.1 adjudication pipeline not run")
class ImmutableParentTests(unittest.TestCase):
    def test_v1_manifest_verifies(self):
        manifest = json.loads((V1 / "sha256_manifest.json").read_text())
        outputs = manifest["outputs"]
        self.assertEqual(len(outputs), 53)
        for rel, meta in outputs.items():
            path = V1 / rel
            self.assertTrue(path.is_file(), rel)
            self.assertEqual(_sha256(path), meta["sha256"], rel)

    def test_v1_1_manifest_covers_outputs(self):
        manifest = json.loads((OUT / "sha256_manifest.json").read_text())
        self.assertGreaterEqual(len(manifest["outputs"]), 33)
        self.assertGreaterEqual(len(manifest["inputs"]), 20)
        for rel, meta in manifest["outputs"].items():
            path = OUT / rel
            self.assertTrue(path.is_file(), rel)
            self.assertEqual(_sha256(path), meta["sha256"], rel)
        self.assertIn("results.md", manifest["outputs"])
        self.assertIn("methodology.md", manifest["outputs"])
        self.assertIn("limitations_and_interpretation.md", manifest["outputs"])
        self.assertIn("final_audit.md", manifest["outputs"])

    def test_required_deliverables_and_figures_exist(self):
        required = [
            "results.md",
            "methodology.md",
            "within_grid_adjustment.csv",
            "recovery_ordering_patterns.csv",
            "basin_pattern_distribution.csv",
            "spatial_longitudinal_decomposition.csv",
            "limitations_and_interpretation.md",
            "provenance_manifest.json",
            "sha256_manifest.json",
            "final_audit.md",
        ]
        for name in required:
            self.assertTrue((OUT / name).is_file(), name)
        figures = sorted((OUT / "figures").glob("*.png"))
        self.assertGreaterEqual(len(figures), 4)
        for figure in figures:
            self.assertGreater(figure.stat().st_size, 10_000, figure.name)


@unittest.skipUnless(READY, "v1.1 adjudication pipeline not run")
class PairIdentityAndOutcomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.within = pd.read_parquet(OUT / "datasets" / "within_grid_pairs.parquet")
        cls.events = pd.read_parquet(V1 / "datasets" / "event_history.parquet").set_index("event_key")

    def test_exact_363_pair_identity(self):
        d = self.within
        self.assertEqual(len(d), 363)
        self.assertEqual(d["pair_id"].nunique(), 363)
        self.assertEqual(d["exposed_event_key"].nunique(), 363)
        self.assertEqual(d["control_event_key"].nunique(), 363)
        self.assertEqual(d["exposed_grid_key"].nunique(), 358)
        self.assertTrue((d["exposed_grid_key"] == d["control_grid_key"]).all())
        self.assertTrue((d["exposed_grid_id"] == d["control_grid_id"]).all())
        self.assertTrue((d["exposed_event_key"] != d["control_event_key"]).all())
        self.assertTrue((d["exposed_D"] == 1).all())
        self.assertTrue((d["control_D"] == 0).all())
        self.assertTrue((d["exposed_basin"] == d["control_basin"]).all())
        self.assertTrue(d["exposed_recovery_achieved_ndvi"].notna().all())
        self.assertTrue(d["control_recovery_achieved_ndvi"].notna().all())

    def test_outcome_coding_matches_frozen_events(self):
        d = self.within
        for side in ("exposed", "control"):
            merged = d[[f"{side}_event_key", f"{side}_recovery_achieved_ndvi"]].merge(
                self.events[["recovery_achieved_ndvi"]],
                left_on=f"{side}_event_key",
                right_index=True,
                how="left",
            )
            self.assertTrue(merged[f"{side}_recovery_achieved_ndvi"].notna().all())
            self.assertTrue(
                (
                    merged[f"{side}_recovery_achieved_ndvi"]
                    == merged["recovery_achieved_ndvi"]
                ).all()
            )

    def test_unadjusted_rd_and_discordance(self):
        d = self.within
        diff = (
            d["exposed_recovery_achieved_ndvi"]
            - d["control_recovery_achieved_ndvi"]
        )
        self.assertAlmostEqual(float(diff.mean()), 0.2231404958677686, places=12)
        self.assertEqual(int((diff != 0).sum()), 141)
        self.assertEqual(int(((diff == 1)).sum()), 111)
        self.assertEqual(int(((diff == -1)).sum()), 30)
        self.assertEqual(int(d["exposed_recovery_achieved_ndvi"].sum()), 309)
        self.assertEqual(int(d["control_recovery_achieved_ndvi"].sum()), 228)

    def test_reported_m0_matches_pair_mean(self):
        d = self.within
        rd = float(
            (
                d["exposed_recovery_achieved_ndvi"]
                - d["control_recovery_achieved_ndvi"]
            ).mean()
        )
        m0 = _out("within_grid_adjustment.csv").set_index("model").loc["Model 0"]
        self.assertAlmostEqual(float(m0["risk_difference"]), rd, places=12)
        self.assertEqual(int(m0["n_pairs"]), 363)
        self.assertEqual(int(m0["n_events"]), 726)
        self.assertEqual(int(m0["n_unique_exposed_grids"]), 358)
        self.assertEqual(int(m0["n_discordant_pairs"]), 141)

    def test_within_grid_balance_remains_imbalanced(self):
        balance = _out("balance_recomputed.csv").set_index("covariate")
        self.assertAlmostEqual(
            abs(float(balance.loc["gap_months", "A1_within_primary_smd_after"])),
            0.175252,
            places=5,
        )
        self.assertAlmostEqual(
            abs(float(balance.loc["stress_duration_months", "A1_within_primary_smd_after"])),
            0.169626,
            places=5,
        )
        self.assertAlmostEqual(
            abs(float(balance.loc["year", "A1_within_primary_smd_after"])),
            0.154763,
            places=5,
        )
        between = _out("balance_recomputed.csv").set_index("covariate")
        self.assertLessEqual(
            float(between["A2_between_primary_smd_after"].abs().max()), 0.10
        )


@unittest.skipUnless(READY, "v1.1 adjudication pipeline not run")
class ModelReproducibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.long = pd.read_parquet(OUT / "datasets" / "within_grid_pair_long.parquet")
        cls.adjustment = _out("within_grid_adjustment.csv").set_index("model")

    def test_m0_point_and_bootstrap_ci_reproduce(self):
        fit = pair_fe_lpm(self.long, [], n_boot=2000, seed=config.SEED)
        row = self.adjustment.loc["Model 0"]
        self.assertAlmostEqual(float(fit.params[0]), float(row["risk_difference"]), places=12)
        self.assertAlmostEqual(
            float(fit.ci_bootstrap_low), float(row["ci_low"]), places=12
        )
        self.assertAlmostEqual(
            float(fit.ci_bootstrap_high), float(row["ci_high"]), places=12
        )
        self.assertEqual(fit.n_clusters, 358)
        self.assertEqual(len(fit.bootstrap_draws), 2000)
        self.assertEqual(fit.n_discordant, 141)

    def test_m1_point_estimate_reproduces(self):
        covariates = list(config.MODELS[1][2])
        fit = pair_fe_lpm(
            self.long, covariates, n_boot=50, seed=config.SEED + 10
        )
        row = self.adjustment.loc["Model 1"]
        self.assertAlmostEqual(float(fit.params[0]), float(row["risk_difference"]), places=12)
        self.assertEqual(fit.n_clusters, 358)

    def test_cluster_handling_is_exposed_grid(self):
        diagnostics = _out("within_grid_model_diagnostics.csv").set_index("model")
        for model in ("Model 0", "Model 1", "Model 2", "Model 3"):
            self.assertEqual(int(diagnostics.loc[model, "n_clusters"]), 358)
            self.assertEqual(int(diagnostics.loc[model, "bootstrap_draws"]), 2000)
        # For within-grid pairs both sides share the grid, so the two-way
        # analytic interval collapses to the one-way interval.
        coefficients = _out("within_grid_adjustment_coefficients.csv")
        d_rows = coefficients[coefficients["term"] == "D"]
        for _, row in d_rows.iterrows():
            self.assertAlmostEqual(
                float(row["ci_low_oneway"]), float(row["ci_low_twoway"]), places=12
            )
            self.assertAlmostEqual(
                float(row["ci_high_oneway"]), float(row["ci_high_twoway"]), places=12
            )

    def test_time_to_recovery_or_is_reproduced_and_interpreted(self):
        verification = _out("time_to_recovery_verification.csv")
        self.assertTrue(bool(verification["match"].all()))
        or_row = verification.set_index("quantity").loc["discrete_time_hazard_or"]
        self.assertAlmostEqual(float(or_row["v1"]), 1.9976187478, places=8)
        self.assertIn("hazard odds ratio", str(or_row["interpretation"]))


@unittest.skipUnless(READY, "v1.1 adjudication pipeline not run")
class PatternAtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patterns = pd.read_parquet(OUT / "datasets" / "pattern_events.parquet")
        cls.summary = _out("recovery_ordering_patterns.csv")
        cls.basin = _out("basin_pattern_distribution.csv")
        cls.ordering = _out("all_three_recovery_order.csv")

    def test_pattern_counts_sum_to_eligible_denominator(self):
        self.assertEqual(len(self.patterns), 13123)
        self.assertEqual(int((self.patterns["D"] == 1).sum()), 2103)
        self.assertEqual(int((self.patterns["D"] == 0).sum()), 11020)
        self.assertEqual(int(self.summary["n"].sum()), 13123)
        self.assertEqual(int(self.summary.loc[self.summary["pattern"] == "all_recovered", "n"].iloc[0]), 7137)
        self.assertAlmostEqual(float(self.summary["pct_of_eligible"].sum()), 1.0, places=12)
        reconciliation = _out("pattern_count_reconciliation.csv")
        self.assertTrue(bool(reconciliation["match"].all()))

    def test_eight_defined_patterns_and_no_missing_flags(self):
        self.assertEqual(len(self.summary), 8)
        self.assertEqual(
            set(self.summary["pattern"]),
            {name for name, _ in config.PATTERNS},
        )
        flags = [
            "recovery_achieved_ndvi",
            "recovery_achieved_lst",
            "recovery_achieved_sm",
        ]
        self.assertEqual(int(self.patterns[flags].isna().sum().sum()), 0)
        self.assertTrue(self.patterns["pattern"].notna().all())

    def test_recovery_times_observed_only_when_recovered(self):
        for short in ("ndvi", "lst", "sm"):
            recovered = self.patterns[f"recovery_achieved_{short}"] == 1
            times = self.patterns[f"rec_time_{short}"]
            self.assertTrue(times[recovered].notna().all(), short)
            self.assertTrue(times[~recovered].isna().all(), short)
            observed = times[recovered]
            self.assertTrue(observed.between(2, 6).all(), short)
        self.assertEqual(int((self.patterns["all3_rec_time"] == 1).sum()), 7137)

    def test_pattern_d_association_grid_clustered(self):
        pooled = self.summary.set_index("pattern")
        self.assertEqual(int(pooled.loc["all_recovered", "n_D1"]), 1188)
        self.assertEqual(int(pooled.loc["all_recovered", "n_D0"]), 5949)
        self.assertAlmostEqual(
            float(pooled.loc["all_recovered", "risk_difference_D1_minus_D0"]),
            0.025071,
            places=6,
        )
        for _, row in self.summary.iterrows():
            self.assertEqual(int(row["bootstrap_draws"]), 2000)
            self.assertLessEqual(
                float(row["risk_difference_ci_low"]),
                float(row["risk_difference_D1_minus_D0"]) + 1e-6,
            )
            self.assertGreaterEqual(
                float(row["risk_difference_ci_high"]),
                float(row["risk_difference_D1_minus_D0"]) - 1e-6,
            )

    def test_multinomial_identified_contrasts(self):
        multi = _out("pattern_d_multinomial.csv")
        self.assertEqual(len(multi), 7)
        self.assertTrue(bool(multi["converged"].all()))
        self.assertNotIn("all_recovered", set(multi["pattern_vs_all_recovered"]))
        for _, row in multi.iterrows():
            self.assertLessEqual(
                float(row["ci_low_odds_ratio"]),
                float(row["odds_ratio"]) + 1e-6,
            )
            self.assertGreaterEqual(
                float(row["ci_high_odds_ratio"]),
                float(row["odds_ratio"]) - 1e-6,
            )
            self.assertAlmostEqual(
                float(row["odds_ratio"]), float(np.exp(row["log_odds"])), places=12
            )
        ndvi_only = multi.set_index("pattern_vs_all_recovered").loc["ndvi_only"]
        self.assertAlmostEqual(float(ndvi_only["odds_ratio"]), 0.558092, places=6)

    def test_basin_shares_sum_within_each_basin(self):
        self.assertEqual(set(self.basin["basin"]), set(config.BASINS) | {"POOLED"})
        for basin, sub in self.basin.groupby("basin"):
            self.assertEqual(len(sub), 8, basin)
            self.assertAlmostEqual(float(sub["pct_of_eligible"].sum()), 1.0, places=12)
        pooled = self.basin[self.basin["basin"] == "POOLED"]
        self.assertEqual(int(pooled["n"].sum()), 13123)
        for basin in config.BASINS:
            expected = int((self.patterns["basin"] == basin).sum())
            observed = int(self.basin[self.basin["basin"] == basin]["n"].sum())
            self.assertEqual(observed, expected, basin)

    def test_all_three_ordering_counts_sum_to_7137(self):
        self.assertEqual(len(self.ordering), 91)  # 7 groups x 13 categories
        pooled = self.ordering[self.ordering["basin"] == "POOLED"]
        self.assertEqual(len(pooled), 13)
        self.assertEqual(int(pooled["n"].sum()), 7137)
        self.assertEqual(pooled["order_category"].nunique(), 13)
        self.assertAlmostEqual(float(pooled["pct_of_all3"].sum()), 1.0, places=12)
        for basin in config.BASINS:
            sub = self.ordering[self.ordering["basin"] == basin]
            expected = int(
                (
                    (self.patterns["basin"] == basin)
                    & (self.patterns["all3_rec_time"] == 1)
                ).sum()
            )
            self.assertEqual(int(sub["n"].sum()), expected, basin)
        reconciliation = _out("ordering_count_reconciliation.csv")
        self.assertTrue(bool(reconciliation["match"].all()))


@unittest.skipUnless(READY, "v1.1 adjudication pipeline not run")
class DecompositionTests(unittest.TestCase):
    def test_six_row_decomposition_consistency(self):
        decomposition = _out("spatial_longitudinal_decomposition.csv")
        self.assertEqual(len(decomposition), 6)
        self.assertEqual(
            list(decomposition["comparison"]),
            [
                "Naive pooled D1 vs D0",
                "Between-grid matched, unadjusted",
                "Within-grid matched, unadjusted",
                "Within-grid adjusted, Model 1",
                "Within-grid adjusted, Model 2",
                "Preferred all-pairs, unadjusted",
            ],
        )
        within = decomposition.set_index("comparison").loc[
            "Within-grid matched, unadjusted"
        ]
        m0 = _out("within_grid_adjustment.csv").set_index("model").loc["Model 0"]
        self.assertAlmostEqual(
            float(within["risk_difference"]), float(m0["risk_difference"]), places=12
        )
        self.assertEqual(int(within["n_pairs"]), 363)
        self.assertEqual(int(within["n_events"]), 726)
        self.assertEqual(int(within["n_unique_grids"]), 358)

        naive = decomposition.set_index("comparison").loc["Naive pooled D1 vs D0"]
        naive_saved = _out("naive_pooled_comparison.csv").iloc[0]
        self.assertAlmostEqual(
            float(naive["risk_difference"]),
            float(naive_saved["risk_difference"]),
            places=12,
        )
        self.assertEqual(int(naive["n_events"]), 13123)

        allpairs = decomposition.set_index("comparison").loc[
            "Preferred all-pairs, unadjusted"
        ]
        allpairs_saved = _out("adjustment_sensitivity.csv")
        allpairs_saved = allpairs_saved[
            (allpairs_saved["analysis_set"] == config.ALL_PAIRS_SET)
            & (allpairs_saved["model"] == "Model 0")
        ].iloc[0]
        self.assertAlmostEqual(
            float(allpairs["risk_difference"]),
            float(allpairs_saved["risk_difference"]),
            places=12,
        )

    def test_sensitivity_sets_are_labelled_between_grid(self):
        decomposition = _out("sensitivity_decomposition.csv")
        for set_name in config.SENSITIVITY_SETS:
            sub = decomposition[decomposition["analysis_set"] == set_name]
            self.assertEqual(len(sub), 4)
            self.assertIn("between-grid", sub["set_role"].iloc[0])
            self.assertIn("not substitutes for A1", sub["estimand_note"].iloc[0])


if __name__ == "__main__":
    unittest.main()
