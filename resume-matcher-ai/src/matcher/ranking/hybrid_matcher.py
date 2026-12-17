"""CPU-only, explainable hybrid ranker using a single job-catalog TF-IDF index."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Iterable

from sklearn.feature_extraction.text import TfidfVectorizer

from matcher.taxonomy.normalizer import extract_skills

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "hybrid_ranker.json"
COMPONENTS = ("mandatory", "preferred", "text_similarity", "experience_alignment")


def load_config(path: str | Path = DEFAULT_CONFIG) -> dict[str, Any]:
    """Validate external weights and guardrail settings."""
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    weights = config["weights"]
    if set(weights) != set(COMPONENTS):
        raise ValueError("Expected exactly four scoring components")
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or not 0 <= x <= 1
           for x in weights.values()) or not math.isclose(sum(weights.values()), 1.0, abs_tol=1e-9):
        raise ValueError("Weights must be finite, in [0, 1], and sum to 1")
    cap = config["mandatory_cap"]
    if not 0 <= cap["threshold"] <= 1 or not 0 <= cap["maximum_score"] <= 100:
        raise ValueError("Invalid mandatory-skill cap")
    if not isinstance(config["model_version"], str) or not config["model_version"].strip():
        raise ValueError("Model version must be nonempty")
    return config


def _skill_set(values: Iterable[str], *, keep_unknown: bool) -> set[str]:
    if isinstance(values, (str, bytes)):
        raise TypeError("Skill lists must be iterable collections of strings")
    skills: set[str] = set()
    for value in values:
        if not isinstance(value, str):
            raise TypeError("Each skill must be a string")
        detected = extract_skills(value)["canonical_skills"]
        skills.update(detected)
        if not detected and value.strip() and keep_unknown:
            # Do not silently discard an unrecognized mandatory requirement.
            skills.add("unmapped:" + " ".join(value.casefold().split()))
    return skills


def _candidate_skills(candidate: dict) -> set[str]:
    # Explicit technical skills only; a trusted technical summary may fill
    # missing structured skills. Do not score demographic/profile metadata.
    raw = candidate.get("raw_skills", candidate.get("canonical_skills"))
    if raw is not None:
        return _skill_set(raw, keep_unknown=False)
    return set(extract_skills(candidate.get("technical_text", ""))["canonical_skills"])


def _job_skills(job: dict) -> tuple[set[str], set[str]]:
    required = _skill_set(job.get("required_skills", []), keep_unknown=True)
    preferred = _skill_set(job.get("preferred_skills", []), keep_unknown=True) - required
    return required, preferred


def _technical_document(record: dict, skills: set[str]) -> str:
    # technical_text must contain role-related project/skills evidence only.
    # Freeform resume_text, titles, names, city and university are not ingested
    # automatically. The upstream sanitizer owns that trust boundary.
    summary = record.get("technical_text", "")
    if not isinstance(summary, str):
        raise TypeError("technical_text must be a string")
    return " ".join(sorted(s for s in skills if not s.startswith("unmapped:"))) + " " + summary


def _experience(candidate: dict, job: dict) -> float:
    minimum = job.get("min_years_exp")
    actual = candidate.get("years_exp")
    for number in (minimum, actual):
        if number is not None and (
            isinstance(number, bool) or not isinstance(number, (int, float))
            or not math.isfinite(number) or number < 0
        ):
            raise ValueError("Experience must be a finite, nonnegative number")
    if minimum is None or minimum == 0:
        return 1.0  # no experience minimum to satisfy
    if actual is None:
        return 0.0
    return min(actual / minimum, 1.0)


def _coverage(candidate: set[str], desired: set[str], *, empty: float) -> float:
    return len(candidate & desired) / len(desired) if desired else empty


def keyword_baseline_score(candidate: dict, job: dict) -> float:
    """Pure canonical keyword coverage; no experience, weights, or text cosine."""
    required, preferred = _job_skills(job)
    return 100.0 * _coverage(_candidate_skills(candidate), required | preferred, empty=0.0)


class HybridMatcher:
    """Fit one vocabulary on job technical documents; cache vectors for reuse."""

    def __init__(self, jobs: Iterable[dict], config_path: str | Path = DEFAULT_CONFIG):
        self.config = load_config(config_path)
        self.jobs: dict[str, dict] = {}
        self.requirements: dict[str, tuple[set[str], set[str]]] = {}
        documents: list[str] = []
        for job in jobs:
            job_id = job["job_id"]
            if not isinstance(job_id, str) or not job_id or job_id in self.jobs:
                raise ValueError("Job IDs must be nonempty and unique")
            self.jobs[job_id] = dict(job)
            required, preferred = _job_skills(job)
            self.requirements[job_id] = (required, preferred)
            documents.append(_technical_document(job, required | preferred))
        self.positions = {job_id: index for index, job_id in enumerate(self.jobs)}
        settings = dict(self.config["tfidf"])
        settings["ngram_range"] = tuple(settings["ngram_range"])
        self.vectorizer = TfidfVectorizer(**settings)
        self.job_vectors = None
        if documents:
            try:
                self.job_vectors = self.vectorizer.fit_transform(documents)
            except ValueError as exc:
                # Empty, punctuation-only catalog has no TF-IDF vocabulary.
                if "empty vocabulary" not in str(exc).lower():
                    raise

    def _components(self, candidate: dict, skills: set[str], job: dict,
                    requirements: tuple[set[str], set[str]], cosine: float) -> dict:
        job_id = job["job_id"]
        required, preferred = requirements
        values = {
            "mandatory": _coverage(skills, required, empty=1.0),
            "preferred": _coverage(skills, preferred, empty=0.0),
            "text_similarity": min(max(float(cosine), 0.0), 1.0),
            "experience_alignment": _experience(candidate, job),
        }
        # An empty record is not evidence of a fit. Do not let vacuous
        # constraints or experience alone create a misleading score.
        if (not required and not preferred and not job.get("technical_text", "").strip()) or (
            not skills and not candidate.get("technical_text", "").strip()
        ):
            values = {name: 0.0 for name in COMPONENTS}
        weights = self.config["weights"]
        points = {name: 100.0 * values[name] * weights[name] for name in COMPONENTS}
        uncapped = min(max(sum(points.values()), 0.0), 100.0)
        guardrail = self.config["mandatory_cap"]
        cap_applied = values["mandatory"] < guardrail["threshold"] and uncapped > guardrail["maximum_score"]
        final = min(uncapped, guardrail["maximum_score"]) if values["mandatory"] < guardrail["threshold"] else uncapped
        missing = sorted(required - skills)
        return {
            "job_id": job_id,
            "score": round(final, 4),
            "matched_required": sorted(required & skills),
            "missing_required": missing,
            "matched_preferred": sorted(preferred & skills),
            "missing_preferred": sorted(preferred - skills),
            "score_breakdown": {name: round(points[name], 4) for name in COMPONENTS},
            "component_scores": {name: round(100.0 * values[name], 4) for name in COMPONENTS},
            "uncapped_score": round(uncapped, 4),
            "cap_applied": cap_applied,
            "model_version": self.config["model_version"],
            "upskilling_tip": f"Build a practical project covering {missing[0]}." if missing else None,
        }

    def rank(self, candidate: dict, job_ids: Iterable[str] | None = None) -> list[dict]:
        ids = list(self.jobs if job_ids is None else dict.fromkeys(job_ids))
        if any(job_id not in self.jobs for job_id in ids):
            raise KeyError("Unknown job ID")
        if not ids:
            return []
        skills = _candidate_skills(candidate)
        similarities = [0.0] * len(ids)
        if self.job_vectors is not None:
            vector = self.vectorizer.transform([_technical_document(candidate, skills)])
            # TF-IDF defaults to unit L2 norms; sparse dot product is cosine.
            subset = self.job_vectors[[self.positions[job_id] for job_id in ids]]
            similarities = (subset @ vector.T).toarray().ravel()
        ranked = [self._components(candidate, skills, self.jobs[job_id],
                                   self.requirements[job_id], similarity)
                  for job_id, similarity in zip(ids, similarities)]
        return sorted(ranked, key=lambda row: (-row["score"], row["job_id"]))

    def score(self, candidate: dict, job_id: str) -> dict:
        return self.rank(candidate, [job_id])[0]

    def score_external(self, candidate: dict, job: dict) -> dict:
        """Score an ad-hoc job using the already-fitted, read-only vocabulary.

        Never fit or insert the new job into the catalog. Both documents are
        transformed together, so simultaneous API requests share no job state.
        """
        skills = _candidate_skills(candidate)
        required, preferred = _job_skills(job)
        cosine = 0.0
        if self.job_vectors is not None:
            vectors = self.vectorizer.transform([
                _technical_document(candidate, skills),
                _technical_document(job, required | preferred),
            ])
            cosine = float((vectors[0] @ vectors[1].T).toarray()[0, 0])
        return self._components(candidate, skills, job, (required, preferred), cosine)


def match_candidate_to_job(candidate: dict, job: dict,
                           config_path: str | Path = DEFAULT_CONFIG) -> dict:
    """Convenience wrapper; reuse HybridMatcher for a real indexed catalog."""
    return HybridMatcher([job], config_path).score(candidate, job["job_id"])
