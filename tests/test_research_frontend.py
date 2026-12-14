"""Integration tests for the REBOUND research frontend and its API additions.

These tests read the real corrected outputs and verify that the frontend-facing
store/API expose the actual eligibility flow, designs, and coverage caveats.
They skip only when the corresponding result package is absent.
"""

from __future__ import annotations

import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

from rebound.api import store
from rebound.api.server import _sanitize, build_server

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
LAYER0 = ROOT / "results" / "corrected" / "phase5-v1"
LAYER1 = ROOT / "results" / "corrected" / "layer1-v2-final"
STAGE3 = ROOT / "results" / "corrected" / "stage3-v2-final"
RECOVERY = ROOT / "results" / "research_extensions" / "recovery_memory"


def _require(path: Path) -> bool:
    return path.is_file()


class StoreFrontendTests(unittest.TestCase):
    def test_health_lists_all_frontend_stages(self):
        health = store.health()
        for key in ("layer0", "layer1", "stage3", "recovery_memory", "recovery_memory_v1_1"):
            self.assertIn(key, health["stages"])
        self.assertEqual(health["service"], "rebound-api")

    @unittest.skipUnless(
        _require(LAYER0 / "consolidated-layer0-selected" / "six_basin_layer0_summary.csv"),
        "Layer 0 summary not available",
    )
    def test_layer0_summary_and_selected_runs(self):
        payload = store.layer0_summary()
        frame = pd.DataFrame(payload["per_basin"])
        self.assertEqual(len(frame), 6)
        self.assertEqual(set(frame["basin"]), set(store.BASINS))
        mahanadi = frame[frame["basin"] == "mahanadi"].iloc[0]
        self.assertEqual(mahanadi["selected_run"], "mahanadi-layer0-rerun")
        self.assertEqual(mahanadi["coverage"], "limited-AOI pilot")
        self.assertIn("1,102", mahanadi["coverage_caveat"])
        godavari = frame[frame["basin"] == "godavari"].iloc[0]
        self.assertIn("July", godavari["coverage_caveat"])
        json.dumps(_sanitize(payload), allow_nan=False, default=str)

    @unittest.skipUnless(
        _require(LAYER0 / "consolidated-layer0-selected" / "six_basin_layer0_summary.csv"),
        "Layer 0 summary not available",
    )
    def test_layer0_basin_has_monthly_coverage_and_july_caveat(self):
        detail = store.layer0_basin("godavari")
        self.assertEqual(detail["basin"], "godavari")
        self.assertEqual(len(detail["monthly"]), 240)
        self.assertIsNotNone(detail["july_lst_partial_grids"])
        self.assertGreater(detail["july_lst_partial_grids"], 0)
        self.assertTrue(detail["coverage_histogram"])
        json.dumps(_sanitize(detail), allow_nan=False, default=str)

    @unittest.skipUnless(
        _require(LAYER1 / "combined" / "combined_provenance_manifest.json"),
        "Layer 1 outputs not available",
    )
    def test_layer1_summary_reports_direction_and_validation(self):
        payload = store.layer1_summary()
        self.assertEqual(len(payload["comparison"]), 6)
        self.assertIs(payload["validation"]["all_passed"], True)
        self.assertEqual(
            payload["facts"]["rdi_direction"],
            {
                "ndvi": "lower_is_stress",
                "lst": "higher_is_stress",
                "soil_moisture": "lower_is_stress",
            },
        )
        self.assertEqual(payload["facts"]["rrm"]["gamma"], 0.75)
        json.dumps(_sanitize(payload), allow_nan=False, default=str)

    @unittest.skipUnless(
        _require(LAYER1 / "godavari" / "basin_monthly_srri.csv"),
        "Layer 1 basin outputs not available",
    )
    def test_layer1_basin_exposes_event_outcomes(self):
        detail = store.layer1_basin("godavari")
        self.assertEqual(len(detail["monthly"]), 240)
        self.assertEqual(set(detail["events_by_indicator"]), {"ndvi", "lst", "soil_moisture"})
        for row in detail["events_by_indicator"].values():
            self.assertIn("recovered", row[0])
            self.assertIn("recovery_failure", row[0])
        json.dumps(_sanitize(detail), allow_nan=False, default=str)

    @unittest.skipUnless(_require(STAGE3 / "stage3_manifest.json"), "Stage 3 not available")
    def test_stage3_summary_excludes_afri_columns(self):
        payload = store.stage3_summary()
        summary = pd.DataFrame(payload["basin_summary"])
        self.assertEqual(len(summary), 6)
        self.assertFalse(any("afri" in column.lower() for column in summary.columns))
        self.assertIn("grids_unknown_srri", summary.columns)
        self.assertTrue((summary["grids_unknown_srri"] > 0).any())
        json.dumps(_sanitize(payload), allow_nan=False, default=str)

    @unittest.skipUnless(
        _require(RECOVERY / "implementation_v1" / "models" / "summary.json"),
        "Recovery Memory v1 not available",
    )
    def test_recovery_v1_eligibility_flow(self):
        payload = store.recovery_memory_summary()
        summary = payload["summary"]
        self.assertEqual(summary["events_total"], 102294)
        self.assertEqual(summary["eligible"], 13123)
        self.assertEqual(summary["D1"], 2103)
        self.assertEqual(summary["D0"], 11020)
        self.assertEqual(summary["all3"], 7137)
        self.assertEqual(summary["matched"]["A1_within_primary"]["pairs"], 363)
        self.assertEqual(summary["within_unique_grids"], 358)
        json.dumps(_sanitize(payload), allow_nan=False, default=str)

    @unittest.skipUnless(
        _require(RECOVERY / "implementation_v1_1" / "provenance_manifest.json"),
        "Recovery Memory v1.1 not available",
    )
    def test_recovery_v1_1_adjudication_tables(self):
        payload = store.recovery_memory_v1_1()
        tables = payload["tables"]
        adjustment = pd.DataFrame(tables["within_grid_adjustment"])
        self.assertEqual(len(adjustment), 4)
        self.assertEqual(int(adjustment.iloc[0]["n_pairs"]), 363)
        self.assertEqual(int(adjustment.iloc[0]["n_unique_exposed_grids"]), 358)
        self.assertAlmostEqual(float(adjustment.iloc[0]["risk_difference"]), 0.223140, places=6)

        decomposition = pd.DataFrame(tables["spatial_longitudinal_decomposition"])
        self.assertEqual(len(decomposition), 6)
        self.assertIn("A1_within_primary", set(decomposition["analysis_set"]))
        self.assertIn("A2_between_primary", set(decomposition["analysis_set"]))

        patterns = pd.DataFrame(tables["recovery_ordering_patterns"])
        self.assertEqual(len(patterns), 8)
        self.assertEqual(int(patterns["n"].sum()), 13123)

        verification = pd.DataFrame(tables["within_grid_pair_verification"])
        self.assertTrue(verification["match"].all())
        json.dumps(_sanitize(payload), allow_nan=False, default=str)

    def test_provenance_lists_sources_and_exclusions(self):
        payload = store.provenance()
        for key in ("layer0", "layer1", "stage3", "recovery_v1", "recovery_v1_1"):
            self.assertIn(key, payload["datasets"])
        self.assertTrue(payload["documents"])
        joined = " ".join(payload["exclusions"]).lower()
        self.assertIn("afri", joined)
        self.assertIn("sss", joined)
        self.assertIn("auc", joined)
        json.dumps(_sanitize(payload), allow_nan=False, default=str)


class FrontendApiTests(unittest.TestCase):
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

    def get(self, path: str):
        url = f"http://127.0.0.1:{self.port}{path}"
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_new_endpoints_are_available(self):
        for path in (
            "/api/layer0",
            "/api/layer0/godavari",
            "/api/layer1",
            "/api/layer1/godavari",
            "/api/stage3",
            "/api/recovery-memory/v1",
            "/api/recovery-memory/v1_1",
            "/api/provenance",
        ):
            status, payload = self.get(path)
            self.assertEqual(status, 200, f"{path}: {payload}")

    def test_document_endpoints(self):
        status, payload = self.get("/api/docs/recovery_v1_1/results")
        self.assertEqual(status, 200)
        self.assertIn("associational", payload["markdown"].lower())

        status, payload = self.get("/api/docs/layer1/methodology")
        self.assertEqual(status, 200)
        self.assertIn("rdi", payload["markdown"].lower())

        status, payload = self.get("/api/docs/not-a-stage/results")
        self.assertEqual(status, 404)

    def test_twin_event_inspector_pair_endpoint(self):
        status, payload = self.get(
            "/api/recovery-memory/pairs?basin=godavari&set=A1_within_primary&limit=5"
        )
        self.assertEqual(status, 200)
        self.assertGreater(payload["returned"], 0)
        pair_id = payload["pairs"][0]["pair_id"]
        status, detail = self.get(f"/api/recovery-memory/pairs/{pair_id}")
        self.assertEqual(status, 200)
        self.assertEqual(detail["pair"]["pair_id"], pair_id)
        self.assertIn("series", detail)


class FrontendSourceTests(unittest.TestCase):
    """Guardrails against re-introducing deferred or non-headline metrics."""

    def test_no_headline_afri_sss_or_auc_metrics(self):
        forbidden_tokens = (
            "afri_mean",
            "sss_mean",
            "cross_basin_auc",
            "AFRI spatial distribution",
            "Mean AFRI",
            "Held-out ROC-AUC",
        )
        files = list((APP / "views").glob("*.py")) + list(APP.glob("*.py"))
        files += list((APP / "pages").glob("*.py"))
        offenders = []
        for path in files:
            text = path.read_text(encoding="utf-8")
            for token in forbidden_tokens:
                if token in text:
                    offenders.append(f"{path.name}: {token}")
            for line in text.splitlines():
                stripped = line.strip()
                if stripped.startswith(("st.metric(", "st.subheader(")) and any(
                    word in stripped for word in ("AFRI", "SSS", "AUC")
                ):
                    offenders.append(f"{path.name}: headline call {stripped[:80]}")
        self.assertEqual(offenders, [], "Headline AFRI/SSS/AUC usage found: " + ", ".join(offenders))

    def test_startup_script_has_health_check_and_configurable_api(self):
        script = (ROOT / "scripts" / "start_app.sh").read_text(encoding="utf-8")
        self.assertIn("/api/health", script)
        self.assertIn("REBOUND_API_URL", script)
        self.assertIn("rebound.api.server", script)


class StreamlitPageTests(unittest.TestCase):
    """Run every page against a live local API and assert it renders cleanly."""

    @classmethod
    def setUpClass(cls):
        try:
            from streamlit.testing.v1 import AppTest  # noqa: F401
        except Exception as exc:  # pragma: no cover - optional dependency
            raise unittest.SkipTest(f"streamlit AppTest unavailable: {exc}")
        cls.server = build_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.previous_url = os.environ.get("REBOUND_API_URL")
        os.environ["REBOUND_API_URL"] = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        if cls.previous_url is None:
            os.environ.pop("REBOUND_API_URL", None)
        else:
            os.environ["REBOUND_API_URL"] = cls.previous_url

    def test_pages_render_without_exceptions(self):
        from streamlit.testing.v1 import AppTest

        pages = [
            "app/views/overview.py",
            "app/views/layer0.py",
            "app/views/layer1.py",
            "app/views/stage3.py",
            "app/views/recovery_memory.py",
            "app/views/methodology.py",
            "app/pages/2_Twin_Event_Inspector.py",
        ]
        for relative in pages:
            with self.subTest(page=relative):
                app = AppTest.from_file(str(ROOT / relative), default_timeout=240)
                app.run()
                self.assertEqual(
                    len(app.exception),
                    0,
                    f"{relative}: " + "; ".join(str(exc) for exc in app.exception),
                )


if __name__ == "__main__":
    unittest.main()
