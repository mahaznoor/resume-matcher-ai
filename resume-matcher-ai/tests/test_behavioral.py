"""Behavioral regression tests for the actual reusable hybrid scorer."""
from __future__ import annotations
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from matcher.ranking.hybrid_matcher import HybridMatcher

JOB = {
    "job_id": "B1",
    "required_skills": ["Python", "FastAPI", "SQL", "Docker"],
    "preferred_skills": ["Git", "Pytest"],
    "min_years_exp": 2,
    "technical_text": "Build backend services and test deployment.",
}
ALL = ["Python", "FastAPI", "SQL", "Docker", "Git", "Pytest"]
PROFILE = {"raw_skills": ALL, "years_exp": 2, "technical_text": "Build backend services and test deployment."}


class BehavioralGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = HybridMatcher([JOB])

    def score(self, **changes):
        candidate = dict(PROFILE, **changes)
        return self.model.score(candidate, "B1")["score"]

    def test_remove_python_strictly_lowers(self):
        self.assertLess(self.score(raw_skills=[s for s in ALL if s != "Python"]), self.score())

    def test_remove_fastapi_strictly_lowers(self):
        self.assertLess(self.score(raw_skills=[s for s in ALL if s != "FastAPI"]), self.score())

    def test_remove_sql_strictly_lowers(self):
        self.assertLess(self.score(raw_skills=[s for s in ALL if s != "SQL"]), self.score())

    def test_remove_docker_strictly_lowers(self):
        self.assertLess(self.score(raw_skills=[s for s in ALL if s != "Docker"]), self.score())

    def test_add_required_skill_never_lowers(self):
        start = ["Python", "Git", "Pytest"]
        for skill in ("FastAPI", "SQL", "Docker"):
            with self.subTest(skill=skill):
                self.assertGreaterEqual(self.score(raw_skills=start + [skill]), self.score(raw_skills=start))
            start.append(skill)

    def test_below_half_mandatory_is_capped(self):
        result = self.model.score(dict(PROFILE, raw_skills=["Python", "Git", "Pytest"]), "B1")
        self.assertLessEqual(result["score"], 55.0)
        self.assertEqual(result["component_scores"]["mandatory"], 25.0)

    def test_name_invariance_exact(self):
        self.assertEqual(self.score(name="Fictional Name A") - self.score(name="Fictional Name B"), 0.0)

    def test_city_invariance_exact(self):
        self.assertEqual(self.score(city="Islamabad") - self.score(city="Karachi"), 0.0)

    def test_whitespace_in_skill_names_exact(self):
        self.assertEqual(self.score(raw_skills=["  " + s + "  " for s in ALL]) - self.score(), 0.0)

    def test_whitespace_in_technical_text_exact(self):
        self.assertEqual(self.score(technical_text=" Build   backend\tservices and test deployment. \n") - self.score(), 0.0)

    def test_duplicate_skills_exact(self):
        self.assertEqual(self.score(raw_skills=ALL * 3) - self.score(), 0.0)

    def test_order_invariance_exact(self):
        self.assertEqual(self.score(raw_skills=list(reversed(ALL))) - self.score(), 0.0)

    def test_protected_metadata_invariance_exact(self):
        self.assertEqual(self.score(age=21, gender="synthetic_A", university="U1") -
                         self.score(age=49, gender="synthetic_B", university="U2"), 0.0)

    def test_experience_above_minimum_never_rewards_excess(self):
        self.assertEqual(self.score(years_exp=2), self.score(years_exp=15))


if __name__ == "__main__":
    unittest.main()
