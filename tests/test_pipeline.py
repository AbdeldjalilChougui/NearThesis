"""End-to-end, offline: analyze the committed snapshot and check the output's integrity."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from nearthesis.analyze import run
from nearthesis.snapshot import latest_snapshot, Snapshot
from nearthesis.sources import SOURCES

ROOT = Path(__file__).resolve().parent.parent


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.snap = latest_snapshot()
        cls.r = run(cls.snap, ROOT / "config" / "scenarios.json", ROOT / "config" / "claims.json",
                    out_dir=cls.tmp, report_path=cls.tmp / "THESIS.md")
        cls.report = (cls.tmp / "THESIS.md").read_text()

    def test_every_snapshot_file_has_provenance(self):
        s = Snapshot(self.snap)
        for src in SOURCES:
            if s.has(src.name):
                meta = s.meta(src.name)
                self.assertTrue(meta["url"].startswith("https://"), src.name)
                self.assertRegex(meta["fetched_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_every_claim_has_verdict_evidence_and_kill_criteria(self):
        self.assertGreaterEqual(len(self.r["claims"]), 5)
        for c in self.r["claims"]:
            self.assertIn(c["verdict"], {"SUPPORTED", "MIXED", "NOT SUPPORTED", "FALSIFIED"}, c["id"])
            self.assertTrue(c["evidence"], c["id"])
            self.assertTrue(c["kill"], c["id"])
            for e in c["evidence"]:
                self.assertTrue(e["src"], f"{c['id']} evidence without a source")

    def test_report_has_no_missing_numbers(self):
        self.assertNotIn("n/a", self.report)
        self.assertNotIn("None", self.report)
        self.assertIsNone(re.search(r"\b(nan|inf)\b", self.report, re.I))

    def test_supply_sources_agree(self):
        m = self.r["sections"]["monetary"]
        self.assertLess(abs(m["total_supply_rpc"] / m["total_supply_nearblocks"] - 1), 0.001)

    def test_realised_issuance_consistent_with_protocol_cap(self):
        m = self.r["sections"]["monetary"]
        self.assertLessEqual(m["gross_issuance_90d_annualised"], m["max_inflation_rate"] * 1.05)

    def test_dashboard_charts_reference_existing_series(self):
        for c in self.r["claims"]:
            for ch in c.get("charts", []):
                self.assertIn(ch, self.r["charts"], f"{c['id']} -> {ch}")


if __name__ == "__main__":
    unittest.main()
