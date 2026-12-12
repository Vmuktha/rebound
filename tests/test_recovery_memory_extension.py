"""Focused tests for the Recovery Memory & Twin-Drought implementation.

The tests read the generated implementation_v1 outputs. They skip when the
pipeline has not been run, but never fabricate an expected value.
"""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from rebound.api import store
from rebound.api.server import build_server

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "research_extensions" / "recovery_memory" / "implementation_v1"
READY = (OUT / "models" / "summary.json").is_file()


def _read(name: str) -> pd.DataFrame:
    return pd.read_parquet(OUT / name)


class RecoveryDataTests(unittest.TestCase):
    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_eligible_and_exposure_counts(self):
        events = _read("datasets/event_history.parquet")
        eligible = events[events["eligible"] == 1]
        self.assertEqual(len(eligible), 13123)
        self.assertEqual(int((eligible["D"] == 1).sum()), 2103)
        self.assertEqual(int((eligible["D"] == 0).sum()), 11020)
        self.assertEqual(int((eligible["all3_rec_time"] == 1).sum()), 7137)
        self.assertEqual(eligible["event_key"].is_unique, True)
        self.assertTrue((eligible["grid_key"] == eligible["basin"] + "|" + eligible["grid_id"].astype(str)).all())

    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_no_future_information_in_exposure(self):
        eligible = _read("datasets/event_history.parquet").query("eligible == 1")
        known = eligible.dropna(subset=["prev_recovery_window_end", "stress_start_date"])
        self.assertTrue((known["prev_recovery_window_end"] < known["stress_start_date"]).all())
        self.assertTrue(eligible["D"].isin([0.0, 1.0]).all())

    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_censoring_is_not_failure_or_recovery(self):
        outcomes = _read("datasets/recovery_outcomes.parquet")
        for short in ("ndvi", "lst", "sm"):
            recovered = outcomes[f"recovery_achieved_{short}"]
            times = outcomes[f"rec_time_{short}"]
            self.assertTrue(recovered.notna().all())
            self.assertTrue(times[recovered == 0].isna().all())
            observed_times = times[recovered == 1].dropna()
            self.assertTrue(observed_times.between(2, 6).all())
            self.assertTrue(times[recovered == 1].notna().all())

    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_phase_space_candidate_set_is_the_all_three_set(self):
        ps = _read("datasets/phase_space.parquet")
        self.assertEqual(len(ps), 7137)
        self.assertEqual(ps["event_key"].is_unique, True)
        self.assertGreater(int(ps["complete_consecutive"].sum()), 0)


class RecoveryMatchingTests(unittest.TestCase):
    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_within_grid_caliper_and_identity(self):
        pairs = pd.read_csv(OUT / "tables" / "experiment_a_matching_counts.csv")
        within = _read("datasets/matched_pairs.parquet").query("set == 'A1_within_primary'")
        self.assertEqual(len(within), 363)
        self.assertEqual(within["exposed_event_key"].is_unique, True)
        self.assertTrue((within["exposed_grid_key"] == within["control_grid_key"]).all())
        self.assertTrue((within["exposed_event_key"] != within["control_event_key"]).all())
        self.assertTrue((within["abs_delta_S_z"] <= 0.25 + 1e-9).all())
        row = pairs[pairs["basin"] == "POOLED"].iloc[0]
        self.assertEqual(int(row["within_D1_with_candidate"]), 370)
        self.assertEqual(int(row["within_D1_feasibility_grid_upper_bound"]), 376)
        self.assertEqual(int(row["within_pairs"]), 363)

    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_between_grid_caliper_and_no_self_match(self):
        between = _read("datasets/matched_pairs.parquet").query("set == 'A2_between_primary'")
        self.assertEqual(len(between), 2031)
        self.assertTrue((between["abs_delta_S_z"] <= 0.25 + 1e-9).all())
        self.assertTrue((between["exposed_grid_key"] != between["control_grid_key"]).all())
        self.assertTrue((between["exposed_event_key"] != between["control_event_key"]).all())
        self.assertTrue((between["exposed_event_key"].str.split("|").str[0] == between["basin"]).all())

    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_preferred_pairs_are_unique_per_exposed_event(self):
        preferred = _read("datasets/matched_pairs.parquet").query("set == 'A_all_primary'")
        self.assertEqual(len(preferred), 2037)
        self.assertEqual(preferred["exposed_event_key"].is_unique, True)
        self.assertEqual(preferred["pair_id"].is_unique, True)

    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_exposure_sensitivity_reproduces_feasibility(self):
        table = pd.read_csv(OUT / "tables" / "experiment_a_exposure_sensitivity.csv")
        pooled = table[table["basin"] == "POOLED"].set_index("exposure_definition")
        primary = pooled.loc["prior_ndvi_nonrecovery"]
        self.assertEqual(int(primary["n_D1"]), 2103)
        self.assertAlmostEqual(float(primary["prevalence"]), 2103 / 13123, places=6)
        self.assertAlmostEqual(float(primary["ndvi_risk_difference"]), 0.032928, places=5)


class RecoveryCensoringTests(unittest.TestCase):
    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_km_censors_non_recovery_at_six_months(self):
        km = pd.read_csv(OUT / "tables" / "experiment_a_km.csv")
        km = km[(km["set"] == "A_all_primary") & (km["month"] == 6)]
        pairs = _read("datasets/matched_pairs.parquet").query("set == 'A_all_primary'")
        exposed_censored = int((pairs["exposed_recovery_achieved_ndvi"] == 0).sum())
        control_censored = int((pairs["control_recovery_achieved_ndvi"] == 0).sum())
        self.assertEqual(int(km.loc[km["group"] == "exposed", "censored"].iloc[0]), exposed_censored)
        self.assertEqual(int(km.loc[km["group"] == "control", "censored"].iloc[0]), control_censored)
        exposed_mean = float(pairs["exposed_recovery_achieved_ndvi"].mean())
        control_mean = float(pairs["control_recovery_achieved_ndvi"].mean())
        self.assertAlmostEqual(
            float(km.loc[km["group"] == "exposed", "cumulative_recovery"].iloc[0]),
            exposed_mean,
            places=6,
        )
        self.assertAlmostEqual(
            float(km.loc[km["group"] == "control", "cumulative_recovery"].iloc[0]),
            control_mean,
            places=6,
        )

    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_time_to_recovery_reports_censoring(self):
        effects = pd.read_csv(OUT / "tables" / "experiment_a_effects.csv")
        row = effects[
            (effects["set"] == "A_all_primary")
            & (effects["basin"] == "POOLED")
            & (effects["outcome"] == "rec_time_ndvi")
        ].iloc[0]
        pairs = _read("datasets/matched_pairs.parquet").query("set == 'A_all_primary'")
        self.assertEqual(int(row["n_censored_exposed"]), int((pairs["exposed_recovery_achieved_ndvi"] == 0).sum()))
        self.assertEqual(int(row["n_censored_control"]), int((pairs["control_recovery_achieved_ndvi"] == 0).sum()))


class RecoveryPlaceboTests(unittest.TestCase):
    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_next_d_is_mechanical_leakage_not_a_placebo(self):
        relation = pd.read_csv(OUT / "tables" / "experiment_d_next_d_relation.csv")
        self.assertEqual(int(relation["n_with_both_next_D_and_current_outcome"].iloc[0]), 4252)
        self.assertEqual(int(relation["n_mismatch"].iloc[0]), 0)
        self.assertAlmostEqual(float(relation["exact_complement_share"].iloc[0]), 1.0)
        placebos = pd.read_csv(OUT / "tables" / "experiment_d_placebos.csv").set_index("test")
        self.assertGreater(float(placebos.loc["next_event_D_leakage_positive_control", "delta_auc"]), 0.4)
        self.assertLess(
            abs(float(placebos.loc["future_event_severity_placebo", "delta_auc"])),
            0.05,
        )


class RecoveryStoreTests(unittest.TestCase):
    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_store_summary_and_pairs(self):
        summary = store.recovery_memory_summary()
        self.assertEqual(summary["summary"]["eligible"], 13123)
        pairs = store.recovery_memory_pairs(basin="godavari", set_name="A1_within_primary", limit=5)
        self.assertLessEqual(pairs["returned"], 5)
        self.assertGreater(pairs["total"], 0)
        detail = store.recovery_memory_pair(pairs["pairs"][0]["pair_id"])
        self.assertEqual(detail["pair"]["basin"], "godavari")
        self.assertEqual(detail["series"]["exposed"]["event_key"], detail["pair"]["exposed_event_key"])
        pooled = store.recovery_memory_pairs(basin="POOLED", set_name="A_all_primary", limit=5)
        self.assertLessEqual(pooled["returned"], 5)
        self.assertGreater(pooled["total"], pairs["total"])


class RecoveryApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = build_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def get(self, path: str) -> tuple[int, dict]:
        url = f"http://127.0.0.1:{self.port}{path}"
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    @unittest.skipUnless(READY, "Recovery Memory pipeline not run")
    def test_summary_and_pair_endpoints(self):
        status, payload = self.get("/api/recovery-memory/summary")
        self.assertEqual(status, 200)
        self.assertEqual(payload["summary"]["eligible"], 13123)
        status, payload = self.get("/api/recovery-memory/pairs?basin=godavari&set=A1_within_primary&limit=2")
        self.assertEqual(status, 200)
        self.assertEqual(payload["returned"], 2)
        pair_id = payload["pairs"][0]["pair_id"]
        status, detail = self.get(f"/api/recovery-memory/pairs/{pair_id}")
        self.assertEqual(status, 200)
        self.assertEqual(detail["pair"]["pair_id"], pair_id)
        self.assertGreater(len(detail["series"]["exposed"]["rows"]), 0)
        status, pooled = self.get(
            "/api/recovery-memory/pairs?basin=POOLED&set=A_all_primary&limit=2"
        )
        self.assertEqual(status, 200)
        self.assertEqual(pooled["returned"], 2)

    def test_docs_and_health(self):
        status, health = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(health["stages"]["recovery_memory"])
        status, payload = self.get("/api/recovery-memory/docs/readme")
        self.assertEqual(status, 200)
        self.assertIn("Recovery Memory", payload["markdown"])

    def test_unknown_pair_returns_404(self):
        status, payload = self.get("/api/recovery-memory/pairs/not-a-pair")
        self.assertEqual(status, 404)
        self.assertIn("error", payload)


if __name__ == "__main__":
    unittest.main()
