"""Hard regression thresholds on the frozen Week 2 Golden Benchmark."""
from __future__ import annotations
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
from evaluate_hybrid import DEFAULT_DATASET, DEFAULT_MANIFEST, evaluate, load_frozen_dataset


class EvaluationGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.manifest = load_frozen_dataset(DEFAULT_DATASET, DEFAULT_MANIFEST)
        cls.report = evaluate(cls.rows)
        cls.hybrid = cls.report["overall"]["Hybrid matcher"]

    def test_ndcg_at_10_release_gate(self):
        self.assertGreaterEqual(self.hybrid["ndcg_at_10"], 0.80)

    def test_precision_at_5_release_gate(self):
        self.assertGreaterEqual(self.hybrid["precision_at_5"], 0.75)

    def test_frozen_dataset_checksum_verified(self):
        self.assertEqual(self.manifest["version"], "golden-v1")
        self.assertEqual(len(self.rows), self.manifest["pairs"])

    def test_golden_query_count_and_size(self):
        self.assertEqual(self.report["query_count"], 12)
        self.assertEqual(self.report["pair_count"], 120)

    def test_four_role_families_preserved(self):
        self.assertEqual(set(self.report["slices"]["role_family"]), {"AI/ML", "Backend", "Frontend", "Data"})

    def test_hard_negatives_are_not_shortlisted(self):
        self.assertEqual(self.hybrid["hard_negatives_top5"], 0.0)
        self.assertGreaterEqual(sum(row["hard_negative"] for row in self.rows) / len(self.rows), 0.20)

    def test_repeat_evaluation_identical(self):
        self.assertEqual(self.report, evaluate(self.rows))

    def test_baseline_and_hybrid_reported(self):
        self.assertEqual(set(self.report["overall"]), {"Keyword baseline", "Hybrid matcher"})
        for model in self.report["overall"].values():
            self.assertTrue(0 <= model["precision_at_5"] <= 1)
            self.assertTrue(0 <= model["ndcg_at_10"] <= 1)


if __name__ == "__main__":
    unittest.main()
