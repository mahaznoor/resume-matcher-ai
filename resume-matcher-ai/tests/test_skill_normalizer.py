"""Week 2 skill-normalization tests (collectable by pytest and unittest)."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from matcher.data_gen import VARIANTS  # noqa: E402
from matcher.taxonomy.normalizer import extract_skills  # noqa: E402


class SkillNormalizerTests(unittest.TestCase):
    def skills(self, text):
        return extract_skills(text)["canonical_skills"]

    def test_resume_example(self):
        self.assertEqual(
            self.skills("NodeJS, Vue 3, C++, sklearn"),
            ["cpp", "nodejs", "scikit-learn", "vue"],
        )

    def test_equivalent_job_description(self):
        self.assertEqual(
            self.skills("Node.js, Vue.js, C++, scikit-learn"),
            self.skills("NodeJS, Vue 3, C++, sklearn"),
        )

    def test_cplusplus(self):
        self.assertEqual(self.skills("C++ and CPP and C++17"), ["cpp"])

    def test_csharp(self):
        self.assertEqual(self.skills("C# / c sharp"), ["csharp"])

    def test_dotnet(self):
        self.assertEqual(self.skills(".NET, .NET Core, dotnet"), ["dotnet"])

    def test_nodejs_punctuation(self):
        self.assertEqual(self.skills("(Node.js), Node JS; NodeJS."), ["nodejs"])

    def test_go_false_positive(self):
        self.assertNotIn("go", self.skills("Google Sheets & good leadership"))

    def test_go_true_positive(self):
        self.assertEqual(self.skills("Go, Golang"), ["go"])

    def test_r_false_positive(self):
        self.assertNotIn("r", self.skills("React, server, REST APIs, Redis"))

    def test_r_true_positive(self):
        self.assertEqual(self.skills("R; R programming"), ["r"])

    def test_empty_string(self):
        self.assertEqual(extract_skills(""), {"canonical_skills": [], "matched_aliases": {}})

    def test_whitespace_only(self):
        self.assertEqual(self.skills(" \t\n "), [])

    def test_duplicate_mentions(self):
        self.assertEqual(
            extract_skills("Python Python python PYTHON")["matched_aliases"],
            {"python": ["Python", "python", "PYTHON"]},
        )

    def test_sorted_unique_skills(self):
        self.assertEqual(self.skills("Vue3, Python, python3, Docker, Vue.js"), ["docker", "python", "vue"])

    def test_raw_aliases_preserved(self):
        self.assertEqual(
            extract_skills("NodeJS / Node.js / NODE JS")["matched_aliases"]["nodejs"],
            ["NodeJS", "Node.js", "NODE JS"],
        )

    def test_multiword_whitespace(self):
        self.assertEqual(
            extract_skills("Machine\tLearning; Fast  API")["matched_aliases"],
            {"fastapi": ["Fast  API"], "machine-learning": ["Machine\tLearning"]},
        )

    def test_longest_alias_wins(self):
        self.assertEqual(self.skills("React Native; SQL Server; GitHub Actions"), ["github-actions", "react-native", "sql-server"])

    def test_distinct_standalone_alias_still_matches(self):
        self.assertEqual(self.skills("React Native and React"), ["react", "react-native"])

    def test_no_substrings_in_identifiers(self):
        self.assertEqual(self.skills("Pythonista, Node.jsx, C+++, C##, .NETcore, golangX, R_value"), [])

    def test_sentence_punctuation(self):
        self.assertEqual(self.skills("Python. Go; R! C++. .NET."), ["cpp", "dotnet", "go", "python", "r"])

    def test_literal_regex_punctuation(self):
        self.assertEqual(self.skills("nodeXjs, csharpX, xNET, cplus"), [])

    def test_unknown_words(self):
        self.assertEqual(self.skills("Creative leadership and written communication"), [])

    def test_unicode_boundary(self):
        self.assertEqual(self.skills("éGo, Pythoné, éR"), [])

    def test_case_insensitive(self):
        self.assertEqual(self.skills("PYTORCH, DOCKER, SKLEARN"), ["docker", "pytorch", "scikit-learn"])

    def test_non_string_rejected(self):
        with self.assertRaises(TypeError):
            extract_skills(None)

    def test_taxonomy_size_and_uniqueness(self):
        data = json.loads((ROOT / "data" / "taxonomy.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(data), 60)
        aliases = [" ".join(alias.casefold().split()) for items in data.values() for alias in items]
        self.assertGreaterEqual(len(aliases), 80)
        self.assertEqual(len(aliases), len(set(aliases)))

    def test_all_week_one_skill_variants_covered(self):
        for variants in VARIANTS.values():
            canonical_sets = [self.skills(raw) for raw in variants]
            self.assertEqual(len(canonical_sets[0]), 1, variants)
            self.assertTrue(all(result == canonical_sets[0] for result in canonical_sets), variants)

    def test_every_configured_alias_resolves(self):
        data = json.loads((ROOT / "data" / "taxonomy.json").read_text(encoding="utf-8"))
        for canonical, aliases in data.items():
            for alias in aliases:
                with self.subTest(alias=alias):
                    self.assertEqual(self.skills(alias), [canonical])

    def test_works_from_different_cwd(self):
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                self.assertEqual(self.skills("Docker"), ["docker"])
            finally:
                os.chdir(previous)


if __name__ == "__main__":
    unittest.main()
