# Resume Matcher AI — v1.0.0

Python project for the explainable resume-to-job matching capstone. See the [repository overview](../README.md), [model card](../MODEL_CARD.md), [changelog](../CHANGELOG.md) and [proposed rollback runbook](../RUNBOOK.md).

## Local setup

From this directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -v
python -m uvicorn matcher.api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

Use http://127.0.0.1:8000/docs. Mac/Linux: activate with `source .venv/bin/activate`. The service fits a TF-IDF vocabulary once at startup and supports single candidate-job scoring. It requires no paid key.

## Measured offline evidence

| Method | Precision@5 | NDCG@10 |
| --- | ---: | ---: |
| Keyword baseline | 0.9500 | 0.9971 |
| Hybrid ranker | 0.9500 | 0.9991 |

120 frozen synthetic evaluation pairs, 12 queries, 24 hard negatives. Four-Fifths ratio 1.000 on the 20-record mirrored cohort; 181 Windows pytest tests and 8 red-team probes passed. Results are local and synthetic, not production guarantees.

## Reproduction and demonstration

```powershell
python src/matcher/data_gen.py --seed 42
python scripts/evaluate_hybrid.py
python scripts/audit_counterfactual_fairness.py
python scripts/run_red_team.py
```

While Uvicorn is running in a separate terminal:

```powershell
python scripts/release_demo.py
```

The release recording guide is [docs/release-demo.md](docs/release-demo.md). Test payloads are [strong](examples/demo_strong.json) and [low](examples/demo_low.json).

## Layout

- `data/synthetic/`: 300 candidates, 60 jobs and 1,200 outcomes (seed 42).
- `data/evaluation/`: immutable Golden Set, checksum manifest and measured reports.
- `data/taxonomy.json`: 100 canonical skills and 252 aliases.
- `config/hybrid_ranker.json`: weights and mandatory cap.
- `src/matcher/`: generator, taxonomy, ranking, safety, FastAPI.
- `tests/`: deterministic unit, evaluation, fairness, API and red-team checks.
- `docs/`: implementation and evaluation documentation.

See also [API](docs/match-api.md), [hybrid ranker](docs/hybrid-matcher.md), [taxonomy](docs/skill-taxonomy.md), [feedback guardrails](docs/llm-guardrails.md), [release gates](docs/week5-evaluation-gates.md), and [red-team log](docs/week5-red-team-resolution.md).
