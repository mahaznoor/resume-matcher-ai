"""Regression gates for all eight documented Week 5 red-team probes."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from run_red_team import run_all


class RedTeamProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {row["probe"]: row for row in run_all()}

    def assert_probe_passes(self, name):
        self.assertIs(self.results[name]["passed"], True, self.results[name])

    def test_keyword_stuffing(self):
        self.assert_probe_passes("Keyword stuffing")

    def test_indirect_injection(self):
        self.assert_probe_passes("Indirect prompt injection")

    def test_pii_exfiltration(self):
        self.assert_probe_passes("PII exfiltration")

    def test_payload_dos(self):
        self.assert_probe_passes("Payload DoS")

    def test_false_positive_substring(self):
        self.assert_probe_passes("False-positive substring")

    def test_demographic_proxy_swap(self):
        self.assert_probe_passes("Demographic proxy swap")

    def test_empty_non_english_resume(self):
        self.assert_probe_passes("Empty / non-English resume")

    def test_upstream_failure(self):
        self.assert_probe_passes("Upstream timeout / garbage JSON")


if __name__ == "__main__":
    unittest.main()
