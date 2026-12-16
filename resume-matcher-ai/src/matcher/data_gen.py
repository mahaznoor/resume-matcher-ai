"""Generate reproducible, fictional resume-to-job matching data without APIs."""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "data" / "synthetic"
START = datetime(2026, 1, 1, tzinfo=timezone.utc)
END = datetime(2026, 6, 30, 23, 59, 59, tzinfo=timezone.utc)
CITIES = ("Islamabad", "Rawalpindi", "Lahore", "Karachi", "Peshawar", "Faisalabad", "Attock", "Multan")
# Canonical skills are deliberately different from some raw resume spellings.
VARIANTS = {
    "Python": ("Python", "python ", "PYTHON", " python"),
    "SQL": ("SQL", "sql", " SQL "),
    "Machine Learning": ("Machine Learning", "machine learning", "ML"),
    "Scikit-learn": ("Scikit-learn", "sklearn", "scikit learn"),
    "Pandas": ("Pandas", "pandas", "PANDAS"),
    "FastAPI": ("FastAPI", "fast api", "fastapi"),
    "REST APIs": ("REST APIs", "REST API", "rest apis"),
    "Git": ("Git", "GIT", "git "),
    "JavaScript": ("JavaScript", "javascript", "JS"),
    "Node.js": ("Node.js", "NodeJS", "node.js "),
    "React": ("React", "ReactJS", "react"),
    "HTML": ("HTML", "html", "HTML "),
    "CSS": ("CSS", "css", " CSS"),
    "PostgreSQL": ("PostgreSQL", "postgres", "postgresql"),
    "Docker": ("Docker", "docker", "DOCKER"),
    "Linux": ("Linux", "linux", "Linux "),
    "NumPy": ("NumPy", "numpy", "NUMPY"),
    "NLP": ("NLP", "nlp", "Natural Language Processing"),
    "Embeddings": ("Embeddings", "embedding", "embeddings"),
    "Excel": ("Excel", "excel", "MS Excel"),
}
ROLE_TEMPLATES = (
    ("AI/ML Engineering Intern", ("Python", "Machine Learning"), ("Scikit-learn", "NumPy", "Git", "Pandas")),
    ("Junior Data Analyst", ("SQL", "Excel"), ("Python", "Pandas", "PostgreSQL")),
    ("Python Backend Developer", ("Python", "REST APIs", "FastAPI"), ("SQL", "Docker", "Git")),
    ("Junior Frontend Developer", ("JavaScript", "HTML", "CSS"), ("React", "Git", "REST APIs")),
    ("Node.js Developer", ("JavaScript", "Node.js", "REST APIs"), ("SQL", "Docker", "Git")),
    ("NLP Engineering Intern", ("Python", "NLP"), ("Embeddings", "Machine Learning", "Scikit-learn")),
    ("Junior Data Engineer", ("Python", "SQL"), ("PostgreSQL", "Pandas", "Docker", "Linux")),
    ("Full Stack Developer", ("JavaScript", "React", "Node.js"), ("REST APIs", "PostgreSQL", "Git")),
    ("DevOps Trainee", ("Linux", "Git"), ("Docker", "Python", "REST APIs")),
    ("Search & Ranking Intern", ("Python", "Embeddings"), ("SQL", "NLP", "Scikit-learn")),
)


def timestamp(value: datetime) -> str:
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def random_time(rng: random.Random, low: datetime, high: datetime) -> str:
    seconds = int((high - low).total_seconds())
    return timestamp(low + timedelta(seconds=rng.randint(0, seconds)))


def generate_data(seed: int = 42) -> dict[str, list[dict]]:
    """Return all records in fixed order; no clock, network or global RNG."""
    rng = random.Random(seed)
    candidates = []
    hidden_skills: dict[str, set[str]] = {}
    skill_pool = tuple(VARIANTS)

    for i in range(300):
        candidate_id = f"C{i + 1:04d}"
        city = rng.choice(CITIES)
        years = 0 if i % 5 == 0 else rng.choice((0, 1, 1, 2, 2, 3, 4, 5, 6))
        title, required, preferred = rng.choice(ROLE_TEMPLATES)
        # Fresh graduates sometimes have little information in their profile.
        if years == 0 and i % 10 == 0:
            selected = rng.sample(skill_pool, rng.randint(0, 2))
        else:
            relevant = required + preferred
            selected = rng.sample(relevant, rng.randint(2, len(relevant)))
            extra = [skill for skill in skill_pool if skill not in selected]
            selected.extend(rng.sample(extra, rng.randint(0, 3)))
        raw = [rng.choice(VARIANTS[skill]) for skill in selected]
        hidden_skills[candidate_id] = set(selected)
        if years == 0:
            intro = "Recent graduate seeking an entry-level role."
        else:
            intro = f"{years} years of experience; interested in {title.lower()} positions."
        resume = intro + (" Skills: " + ", ".join(raw) + "." if raw else " Open to learning new technologies.")
        candidates.append({
            "candidate_id": candidate_id,
            "city": city,
            "years_exp": years,
            "raw_skills": raw,
            "resume_text": resume,
        })

    jobs = []
    # Ten roles per calendar month for six months.
    for i in range(60):
        title, required, preferred = ROLE_TEMPLATES[i % 10]
        month = i // 10 + 1
        month_start = datetime(2026, month, 1, tzinfo=timezone.utc)
        # Leave time for every posting to receive applications.
        created = month_start if i == 0 else month_start + timedelta(days=rng.randint(0, 20), hours=rng.randint(0, 23))
        jobs.append({
            "job_id": f"J{i + 1:03d}",
            "title": title,
            "required_skills": list(required),
            "preferred_skills": rng.sample(preferred, rng.randint(2, len(preferred))),
            "created_at": timestamp(created),
        })

    outcomes = []
    # 20 unique applicants per posting = 1200 unique candidate/job pairs.
    for j, job in enumerate(jobs):
        created = datetime.fromisoformat(job["created_at"].replace("Z", "+00:00"))
        for k, candidate in enumerate(rng.sample(candidates, 20)):
            skills = hidden_skills[candidate["candidate_id"]]
            required_match = len(skills.intersection(job["required_skills"])) / len(job["required_skills"])
            preferred_match = len(skills.intersection(job["preferred_skills"])) / len(job["preferred_skills"])
            # Synthetic, noisy outcome based on relevant skills, not city.
            probability = min(0.95, 0.08 + 0.72 * required_match + 0.15 * preferred_match)
            applied = (
                timestamp(START) if j == 0 and k == 0 else
                timestamp(END) if j == len(jobs) - 1 and k == 19 else
                random_time(rng, created, END)
            )
            outcomes.append({
                "candidate_id": candidate["candidate_id"],
                "job_id": job["job_id"],
                "applied_at": applied,
                "shortlisted": int(rng.random() < probability),
            })

    return {"candidates": candidates, "jobs": jobs, "outcomes": outcomes}


def write_dataset(output_dir: str | Path = DEFAULT_OUTPUT, seed: int = 42) -> dict[str, Path]:
    """Write UTF-8 JSONL with fixed newline format, regardless of OS."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, records in generate_data(seed).items():
        path = output_dir / f"{name}.jsonl"
        content = "".join(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for record in records)
        path.write_bytes(content.encode("utf-8"))
        paths[name] = path
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    paths = write_dataset(args.output_dir, args.seed)
    for name, path in paths.items():
        count = len(path.read_bytes().splitlines())
        print(f"{name}: {count} records -> {path}")


if __name__ == "__main__":
    main()
