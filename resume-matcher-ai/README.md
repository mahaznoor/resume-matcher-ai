# Resume Matcher AI — Week 1

A CPU-only reproducible foundation for a smart resume-to-job matching assistant. This milestone generates completely fictional candidate profiles, job listings and application outcomes. No external datasets, network calls, GPU or paid API keys are required to generate data.

## Three-step setup

1. Clone your GitHub repository, enter the project directory and create a virtual environment using Python 3.11 or 3.12. Activate it.
   ```bash
   python -m venv .venv
   ```
   Windows PowerShell: ` .venv\Scripts\Activate.ps1 `. macOS/Linux: `source .venv/bin/activate`.
2. Install the pinned dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
3. Reproduce the dataset and run all checks in one command:
   ```bash
   python scripts/reproduce.py
   ```

To generate only data: `python src/matcher/data_gen.py --seed 42`.

To run only tests: `python -m pytest -q`. Standard-library fallback: `python -m unittest discover -s tests -v`.

## Synthetic datasets

Generated and included under `data/synthetic/`:

| File | Count | Fields |
| --- | ---: | --- |
| candidates.jsonl | 300 | candidate_id, city, years_exp, raw_skills, resume_text |
| jobs.jsonl | 60 | job_id, title, required_skills, preferred_skills, created_at |
| outcomes.jsonl | 1,200 | candidate_id, job_id, applied_at, shortlisted |

The fixed seed 42, fixed UTC time window (January 1–June 30, 2026), stable record order and sorted JSON keys ensure byte-identical JSONL output from repeat runs with the same Python version. Data contains mixed-case skills, trailing whitespace, skill aliases and sparse fresh-graduate profiles. All applications reference existing jobs and candidates; application dates cannot precede posting dates. Shortlisting labels are synthetic, noisy binary outcomes based on canonical skill overlap. These labels are for demonstration only and should not be used to claim validated hiring performance or fairness.

## Repository layout

```
src/matcher/data_gen.py      # Seeded data generation
src/matcher/taxonomy/       # Placeholder: Week 2
src/matcher/ranking/        # Placeholder: Week 3
src/matcher/safety/         # Placeholder: Week 4
src/matcher/api/            # Placeholder: Week 3
tests/test_data_gen.py      # Determinism and integrity checks
data/synthetic/             # Generated JSONL
scripts/reproduce.py        # One-command generation + pytest
requirements.txt            # Pinned direct dependencies
.env.example                # Placeholder config, no secrets
```

The generator accepts `--output-dir` for an alternative destination and `--seed` for experiments. Configuration in `.env.example` is illustrative; the Week 1 generator uses CLI arguments and defaults.
