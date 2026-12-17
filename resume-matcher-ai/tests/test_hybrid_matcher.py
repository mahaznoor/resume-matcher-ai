"""Deterministic Week 3 hybrid ranker and offline evaluation unit tests."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from matcher.ranking.hybrid_matcher import (
    DEFAULT_CONFIG, HybridMatcher, keyword_baseline_score, load_config,
    match_candidate_to_job,
)
from evaluate_hybrid import (
    DEFAULT_DATASET, DEFAULT_MANIFEST, evaluate, load_frozen_dataset,
    ndcg_at_k, precision_at_k,
)


def profile(skills, years=2, summary="build validated backend service"):
    return {"raw_skills": skills, "years_exp": years, "technical_text": summary}


def posting(required, preferred=None, minimum=1, job_id="J1", summary="build validated backend service"):
    return {
        "job_id": job_id,
        "required_skills": required,
        "preferred_skills": preferred or [],
        "min_years_exp": minimum,
        "technical_text": summary,
    }


class HybridMatcherTests(unittest.TestCase):
    def test_perfect_match_100(self):
        c = profile(["Python", "SQL", "Git"])
        j = posting(["Python", "SQL"], ["Git"])
        self.assertAlmostEqual(match_candidate_to_job(c, j)["score"], 100.0, places=4)

    def test_mandatory_cap_when_below_half(self):
        c = profile(["Python", "SQL", "Git", "Docker"], summary="same technical project " * 30)
        j = posting(["Python", "SQL", "FastAPI", "Redis", "Java"], ["Git", "Docker"],
                    summary="same technical project " * 30)
        result = match_candidate_to_job(c, j)
        self.assertEqual(result["component_scores"]["mandatory"], 40.0)
        self.assertGreater(result["uncapped_score"], 55.0)
        self.assertEqual(result["score"], 55.0)
        self.assertTrue(result["cap_applied"])

    def test_exact_half_does_not_trigger_cap(self):
        c = profile(["Python", "Git"], summary="same technical project " * 30)
        j = posting(["Python", "SQL"], ["Git"], summary="same technical project " * 30)
        result = match_candidate_to_job(c, j)
        self.assertEqual(result["component_scores"]["mandatory"], 50.0)
        self.assertGreater(result["score"], 55.0)
        self.assertFalse(result["cap_applied"])

    def test_score_bounds_for_multiple_candidates(self):
        jobs = [
            posting(["Python", "SQL"], ["Git"], job_id="J1"),
            posting(["Go"], ["Docker"], job_id="J2"),
            posting([], [], 0, "J3", ""),
        ]
        ranker = HybridMatcher(jobs)
        for c in (profile(["Python", "SQL", "Git"]), profile([]), profile(["Go", "Docker"], 0)):
            for row in ranker.rank(c):
                self.assertGreaterEqual(row["score"], 0)
                self.assertLessEqual(row["score"], 100)
                for value in row["component_scores"].values():
                    self.assertGreaterEqual(value, 0)
                    self.assertLessEqual(value, 100)
                for value in row["score_breakdown"].values():
                    self.assertGreaterEqual(value, 0)
                    self.assertLessEqual(value, 100)

    def test_breakdown_sums_to_uncapped_score(self):
        row = match_candidate_to_job(profile(["Python"]), posting(["Python", "SQL"], ["Git"]))
        self.assertAlmostEqual(sum(row["score_breakdown"].values()), row["uncapped_score"], places=3)

    def test_alias_matching(self):
        row = match_candidate_to_job(profile(["NodeJS", "sklearn", "C++"]),
                                     posting(["Node.js", "scikit-learn", "cpp"]))
        self.assertEqual(row["matched_required"], ["cpp", "nodejs", "scikit-learn"])
        self.assertEqual(row["missing_required"], [])

    def test_missing_skills_and_tip(self):
        row = match_candidate_to_job(profile(["Python"]), posting(["Python", "FastAPI"]))
        self.assertEqual(row["matched_required"], ["python"])
        self.assertEqual(row["missing_required"], ["fastapi"])
        self.assertIn("fastapi", row["upskilling_tip"])

    def test_duplicate_and_overlapping_requirements(self):
        row = match_candidate_to_job(profile(["Python", "python"]),
                                     posting(["Python", "python", "SQL"], ["Python", "Git"]))
        self.assertEqual(row["component_scores"]["mandatory"], 50.0)
        self.assertEqual(row["component_scores"]["preferred"], 0.0)

    def test_unknown_required_skill_is_not_dropped(self):
        row = match_candidate_to_job(profile(["Python"]), posting(["Python", "UnlistedTool"]))
        self.assertIn("unmapped:unlistedtool", row["missing_required"])
        self.assertEqual(row["component_scores"]["mandatory"], 50.0)

    def test_no_required_is_vacuously_satisfied(self):
        row = match_candidate_to_job(profile(["Git"]), posting([], ["Git"]))
        self.assertEqual(row["component_scores"]["mandatory"], 100.0)

    def test_no_preferred_has_zero_preferred_points(self):
        row = match_candidate_to_job(profile(["Python"]), posting(["Python"], []))
        self.assertEqual(row["score_breakdown"]["preferred"], 0.0)

    def test_experience_alignment_fraction(self):
        row = match_candidate_to_job(profile(["Python"], 1), posting(["Python"], minimum=4))
        self.assertEqual(row["component_scores"]["experience_alignment"], 25.0)

    def test_experience_is_bounded(self):
        row = match_candidate_to_job(profile(["Python"], 100), posting(["Python"], minimum=1))
        self.assertEqual(row["component_scores"]["experience_alignment"], 100.0)

    def test_missing_experience(self):
        c = {"raw_skills": ["Python"], "technical_text": ""}
        row = match_candidate_to_job(c, posting(["Python"], minimum=2))
        self.assertEqual(row["component_scores"]["experience_alignment"], 0.0)

    def test_invalid_experience_rejected(self):
        with self.assertRaises(ValueError):
            match_candidate_to_job(profile(["Python"], -1), posting(["Python"]))
        with self.assertRaises(ValueError):
            match_candidate_to_job(profile(["Python"], float("nan")), posting(["Python"]))

    def test_empty_catalog(self):
        self.assertEqual(HybridMatcher([]).rank(profile(["Python"])), [])

    def test_no_vocabulary_has_zero_similarity(self):
        row = match_candidate_to_job(profile([], 0, ""), posting([], [], 0, "J1", ""))
        self.assertEqual(row["component_scores"]["text_similarity"], 0.0)
        self.assertEqual(row["score"], 0.0)

    def test_empty_candidate_has_zero_score(self):
        row = match_candidate_to_job(profile([], 4, ""), posting(["Python"], minimum=1))
        self.assertEqual(row["score"], 0.0)

    def test_vocab_and_index_reused(self):
        ranker = HybridMatcher([posting(["Python"]), posting(["SQL"], job_id="J2")])
        fitted = ranker.job_vectors
        candidate = profile(["Python"])
        self.assertEqual(ranker.rank(candidate), ranker.rank(candidate))
        self.assertIs(ranker.job_vectors, fitted)

    def test_tie_break_by_job_id(self):
        ranker = HybridMatcher([posting(["Python"], job_id="Z"), posting(["Python"], job_id="A")])
        self.assertEqual([r["job_id"] for r in ranker.rank(profile(["Python"]))], ["A", "Z"])

    def test_metadata_not_scored(self):
        ranker = HybridMatcher([posting(["Python"])])
        a = profile(["Python"])
        b = dict(a, city="Lahore", gender="female", age=25, university="Example", name="Private",
                 resume_text="Java Kotlin Rust frontend")
        self.assertEqual(ranker.rank(a), ranker.rank(b))

    def test_keyword_baseline(self):
        self.assertAlmostEqual(keyword_baseline_score(profile(["Python"]), posting(["Python", "SQL"], ["Git"])),
                               100/3, places=8)

    def test_invalid_config_weights(self):
        conf = json.loads(DEFAULT_CONFIG.read_text())
        conf["weights"]["mandatory"] = 0.99
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "config.json"
            p.write_text(json.dumps(conf))
            with self.assertRaises(ValueError):
                load_config(p)

    def test_duplicate_job_id_rejected(self):
        with self.assertRaises(ValueError):
            HybridMatcher([posting(["Python"]), posting(["SQL"])])

    def test_precision_known_case(self):
        self.assertEqual(precision_at_k([3, 2, 1, 0, 2], 5), 0.6)

    def test_ndcg_ideal_and_reversed(self):
        self.assertAlmostEqual(ndcg_at_k([3, 2, 1, 0], 10), 1.0)
        self.assertLess(ndcg_at_k([0, 1, 2, 3], 10), 1.0)
        self.assertEqual(ndcg_at_k([0, 0], 10), 0.0)

    def test_frozen_dataset_contract(self):
        rows, manifest = load_frozen_dataset(DEFAULT_DATASET, DEFAULT_MANIFEST)
        self.assertEqual(len(rows), 120)
        self.assertEqual(len({row["role_family"] for row in rows}), 4)
        self.assertGreaterEqual(sum(row["hard_negative"] for row in rows)/len(rows), .20)
        self.assertEqual(manifest["pairs"], len(rows))

    def test_changed_dataset_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            changed = Path(temp) / "modified.jsonl"
            changed.write_bytes(DEFAULT_DATASET.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                load_frozen_dataset(changed, DEFAULT_MANIFEST)

    def test_evaluation_is_deterministic(self):
        rows, _ = load_frozen_dataset(DEFAULT_DATASET, DEFAULT_MANIFEST)
        a, b = evaluate(rows), evaluate(rows)
        self.assertEqual(a, b)
        self.assertEqual(a["query_count"], 12)
        for metrics in a["overall"].values():
            self.assertTrue(0 <= metrics["precision_at_5"] <= 1)
            self.assertTrue(0 <= metrics["ndcg_at_10"] <= 1)


if __name__ == "__main__":
    unittest.main()
