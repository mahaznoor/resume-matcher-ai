"""Week 1 tests: reproducibility, counts, schemas and data integrity."""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from matcher.data_gen import END, START, generate_data, write_dataset  # noqa: E402


class DataGeneratorTests(unittest.TestCase):
    def test_byte_identical_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            first = write_dataset(base / "first", seed=42)
            second = write_dataset(base / "second", seed=42)
            for name in first:
                self.assertEqual(first[name].read_bytes(), second[name].read_bytes())

    def test_record_counts_and_fields(self):
        data = generate_data(42)
        expected = {
            "candidates": (300, {"candidate_id", "city", "years_exp", "raw_skills", "resume_text"}),
            "jobs": (60, {"job_id", "title", "required_skills", "preferred_skills", "created_at"}),
            "outcomes": (1200, {"candidate_id", "job_id", "applied_at", "shortlisted"}),
        }
        for name, (count, fields) in expected.items():
            self.assertEqual(len(data[name]), count)
            for record in data[name]:
                self.assertEqual(set(record), fields)

    def test_valid_outcomes_and_unique_ids(self):
        data = generate_data(42)
        candidates = {c["candidate_id"] for c in data["candidates"]}
        jobs = {j["job_id"] for j in data["jobs"]}
        self.assertEqual(len(candidates), 300)
        self.assertEqual(len(jobs), 60)
        pairs = set()
        labels = set()
        for app in data["outcomes"]:
            self.assertIn(app["candidate_id"], candidates)
            self.assertIn(app["job_id"], jobs)
            self.assertIs(type(app["shortlisted"]), int)
            self.assertIn(app["shortlisted"], (0, 1))
            labels.add(app["shortlisted"])
            pairs.add((app["candidate_id"], app["job_id"]))
        self.assertEqual(len(pairs), 1200)
        self.assertEqual(labels, {0, 1})

    def test_six_months_and_valid_chronology(self):
        data = generate_data(42)
        parse = lambda value: datetime.fromisoformat(value.replace("Z", "+00:00"))
        jobs = {j["job_id"]: parse(j["created_at"]) for j in data["jobs"]}
        times = []
        for app in data["outcomes"]:
            applied = parse(app["applied_at"])
            self.assertLessEqual(jobs[app["job_id"]], applied)
            self.assertTrue(START <= applied <= END)
            times.append(applied)
        self.assertEqual(min(times), START)
        self.assertEqual(max(times), END)
        self.assertEqual({t.month for t in jobs.values()}, set(range(1, 7)))
        self.assertEqual({t.month for t in times}, set(range(1, 7)))

    def test_realistic_messiness_and_sparse_profiles(self):
        candidates = generate_data(42)["candidates"]
        raw = {skill for c in candidates for skill in c["raw_skills"]}
        self.assertIn("Python", raw)
        self.assertIn("python ", raw)
        self.assertIn("Node.js", raw)
        self.assertIn("NodeJS", raw)
        self.assertTrue(any(c["years_exp"] == 0 and len(c["raw_skills"]) <= 2 for c in candidates))

    def test_different_seed_changes_data(self):
        self.assertNotEqual(generate_data(42), generate_data(43))

    def test_jsonl_is_parseable_and_matches_generator(self):
        with tempfile.TemporaryDirectory() as directory:
            files = write_dataset(directory, 42)
            for name, file in files.items():
                decoded = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
                self.assertEqual(decoded, generate_data(42)[name])


if __name__ == "__main__":
    unittest.main()
