"""Score a fixed synthetic counterfactual cohort; no real demographic data."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from matcher.ranking.hybrid_matcher import HybridMatcher
from matcher.safety.fairness_gate import evaluate_fairness

THRESHOLD = 65.0
JOB = {
    "job_id": "AUDIT-BACKEND",
    "required_skills": ["Python", "FastAPI", "SQL", "Docker"],
    "preferred_skills": ["Git", "Pytest"],
    "min_years_exp": 1,
    "technical_text": "Build Python API services with database persistence and deployment tests.",
}
# Each technical profile is copied exactly into two synthetic audit groups.
# Intentional mix of good and poor matches avoids a vacuous all-zero audit.
PROFILES = (
    ("Python", "FastAPI", "SQL", "Docker", "Git", "Pytest"),
    ("Python", "FastAPI", "SQL", "Docker", "Git"),
    ("Python", "FastAPI", "SQL", "Git", "Pytest"),
    ("Python", "FastAPI", "SQL", "Docker"),
    ("Python", "SQL", "Docker", "Git"),
    ("Python", "SQL"),
    ("Python",),
    ("Java", "Spring Boot"),
    ("React", "CSS"),
    (),
)


def audit_records() -> list[dict]:
    ranker = HybridMatcher([JOB])
    output = []
    for group in ("synthetic_A", "synthetic_B"):
        for skills in PROFILES:
            # Group membership is attached only AFTER the deterministic score.
            candidate = {"raw_skills": list(skills), "years_exp": 1}
            score = ranker.score(candidate, JOB["job_id"])["score"]
            output.append({"group": group, "score": score})
    return output


def run_audit() -> dict:
    records = audit_records()
    result = evaluate_fairness(records, THRESHOLD)
    if len(result["selection_rates"]) < 2 or not all(0 < rate < 1 for rate in result["selection_rates"].values()):
        raise RuntimeError("Audit cohort must contain both selected and rejected records in both groups")
    return {"threshold": THRESHOLD, "records": len(records), **result}


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
