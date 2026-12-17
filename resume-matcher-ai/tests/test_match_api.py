"""FastAPI TestClient contract, bounds, and startup-reuse tests."""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fastapi.testclient import TestClient
from sklearn.feature_extraction.text import TfidfVectorizer
from matcher.api.main import create_app
from matcher.ranking.hybrid_matcher import HybridMatcher


class MatchApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = TestClient(cls.app)
        cls.client.__enter__()
        cls.example = json.loads((ROOT / "examples/match_request.json").read_text())

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def payload(self, **changes):
        data = copy.deepcopy(self.example)
        data.update(changes)
        return data

    def post(self, **changes):
        return self.client.post("/api/v1/match", json=self.payload(**changes))

    def test_health_ready(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "model_version": "hybrid-v1.0"})

    def test_health_before_startup(self):
        with TestClient(create_app()) as initialized:
            self.assertEqual(initialized.get("/healthz").status_code, 200)
        # Without a context manager TestClient does not execute startup.
        client = TestClient(create_app())
        try:
            self.assertEqual(client.get("/healthz").status_code, 503)
        finally:
            client.close()

    def test_valid_payload(self):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(set(data), {"score", "matched_required", "missing_required", "model_version",
                                    "latency_ms", "request_id"})
        self.assertEqual(data["matched_required"], ["fastapi", "python", "sql"])
        self.assertEqual(data["missing_required"], ["docker"])
        self.assertGreaterEqual(data["score"], 0)
        self.assertLessEqual(data["score"], 100)
        self.assertGreaterEqual(data["latency_ms"], 0)
        self.assertRegex(data["request_id"], r"^req_[0-9a-f]{16}$")

    def test_swagger_and_openapi(self):
        self.assertEqual(self.client.get("/docs").status_code, 200)
        schema = self.client.get("/openapi.json").json()
        self.assertIn("post", schema["paths"]["/api/v1/match"])
        self.assertIn("get", schema["paths"]["/healthz"])
        self.assertIn("422", schema["paths"]["/api/v1/match"]["post"]["responses"])

    def test_case_alias_and_deduplication(self):
        response = self.post(candidate_resume=" NodeJS, C++, sklearn; Python Python ",
                             required_skills=["Node.js", "C++", "scikit-learn", " python ", "Python"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["matched_required"], ["cpp", "nodejs", "python", "scikit-learn"])

    def test_false_positive_go(self):
        response = self.post(candidate_resume="Google Sheets and good leadership",
                             required_skills=["Go"], preferred_skills=[])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["missing_required"], ["go"])

    def test_strict_unknown_fields(self):
        self.assertEqual(self.post(extra_field="unexpected").status_code, 422)

    def test_missing_required_field(self):
        data = self.payload()
        del data["candidate_resume"]
        self.assertEqual(self.client.post("/api/v1/match", json=data).status_code, 422)

    def test_resume_wrong_type(self):
        self.assertEqual(self.post(candidate_resume=123).status_code, 422)

    def test_empty_resume(self):
        self.assertEqual(self.post(candidate_resume="   ").status_code, 422)

    def test_oversized_ascii_resume(self):
        self.assertEqual(self.post(candidate_resume="x" * 50001).status_code, 422)

    def test_oversized_unicode_resume(self):
        self.assertEqual(self.post(candidate_resume="é" * 25001).status_code, 422)

    def test_resume_exact_byte_bound(self):
        self.assertEqual(self.post(candidate_resume="Python " + " " * (50000 - 7)).status_code, 200)

    def test_too_many_required_skills(self):
        self.assertEqual(self.post(required_skills=["Python"] * 101, preferred_skills=[]).status_code, 422)

    def test_too_many_preferred_skills(self):
        self.assertEqual(self.post(required_skills=[], preferred_skills=["Python"] * 101).status_code, 422)

    def test_combined_skill_bound(self):
        self.assertEqual(self.post(required_skills=["Python"] * 60,
                                   preferred_skills=["Git"] * 41).status_code, 422)
        self.assertEqual(self.post(required_skills=["Python"] * 60,
                                   preferred_skills=["Git"] * 40).status_code, 200)

    def test_invalid_skill_element(self):
        for values in ([123], [None], [" "], ["x" * 101], "python"):
            with self.subTest(values=values):
                self.assertEqual(self.post(required_skills=values).status_code, 422)

    def test_invalid_experience(self):
        for value in (-1, 61, "1.5", True, None):
            with self.subTest(value=value):
                self.assertEqual(self.post(candidate_years_exp=value).status_code, 422)

    def test_invalid_json(self):
        response = self.client.post("/api/v1/match", content="{ malformed", headers={"Content-Type": "application/json"})
        self.assertEqual(response.status_code, 422)

    def test_invalid_title(self):
        self.assertEqual(self.post(job_title=" ").status_code, 422)
        self.assertEqual(self.post(job_title="x" * 201).status_code, 422)

    def test_sensitive_invalid_value_not_echoed(self):
        secret = "PRIVATE-RESUME-MARKER"
        response = self.post(candidate_resume=secret + "x" * 50001)
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(secret, response.text)

    def test_no_retraining_on_requests(self):
        model = self.app.state.matcher
        catalog = set(model.jobs)
        vectors = model.job_vectors
        with patch.object(TfidfVectorizer, "fit", side_effect=AssertionError("fit during request")), \
             patch.object(TfidfVectorizer, "fit_transform", side_effect=AssertionError("refit during request")), \
             patch.object(HybridMatcher, "__init__", side_effect=AssertionError("new matcher during request")):
            result_one = self.post().json()
            result_two = self.post(required_skills=["Go", "React"]).json()
        self.assertEqual(result_one["model_version"], result_two["model_version"])
        self.assertIs(model, self.app.state.matcher)
        self.assertIs(vectors, model.job_vectors)
        self.assertEqual(catalog, set(model.jobs))

    def test_deterministic_scores_unique_request_ids(self):
        a, b = self.post().json(), self.post().json()
        self.assertEqual(a["score"], b["score"])
        self.assertEqual(a["matched_required"], b["matched_required"])
        self.assertNotEqual(a["request_id"], b["request_id"])

    def test_mandatory_cap_api(self):
        result = self.post(candidate_resume="Python, SQL, Git, Docker",
                           required_skills=["Python", "SQL", "FastAPI", "Redis", "Java"],
                           preferred_skills=["Git", "Docker"]).json()
        self.assertLessEqual(result["score"], 55)

    def test_unmapped_required_retained(self):
        result = self.post(required_skills=["Python", "UnlistedTool"]).json()
        self.assertIn("unmapped:unlistedtool", result["missing_required"])

    def test_no_demographics_in_document(self):
        model = self.app.state.matcher
        a = self.post(candidate_resume="Python SQL FastAPI")
        b = self.post(candidate_resume="Python SQL FastAPI, age 24, city Lahore, name Example Person")
        self.assertEqual(a.json()["score"], b.json()["score"])
        self.assertIs(model, self.app.state.matcher)

    def test_empty_job_scores_zero(self):
        result = self.post(required_skills=[], preferred_skills=[]).json()
        self.assertEqual(result["score"], 0.0)

    def test_score_external_matches_indexed_job(self):
        model = self.app.state.matcher
        job = next(iter(model.jobs.values()))
        candidate = {"raw_skills": ["Python", "SQL"], "years_exp": 1}
        self.assertEqual(model.score(candidate, job["job_id"]), model.score_external(candidate, job))


if __name__ == "__main__":
    unittest.main()
