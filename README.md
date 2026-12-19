# Resume Matcher AI

**Release candidate: v1.0.0 | Model: hybrid-v1.0**

An explainable, CPU-only resume-to-job matching assistant. It returns a 0–100 skill-fit score, matched and missing required skills, and supports grounded offline career guidance. It is a decision-support prototype, not an automated hiring system.

**Demo Recording:** [Watch Project Demo (3:23)](https://drive.google.com/file/d/1f7_iBvlGyctiFLiJFSOWt-xodCpU-BgK/view?usp=sharing)

## Quick start

Clone the repository and open the Python project (source is nested one level):

```powershell
git clone https://github.com/mahaznoor/resume-matcher-ai.git
cd resume-matcher-ai/resume-matcher-ai
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -v
python -m uvicorn matcher.api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

Open [Swagger UI](http://127.0.0.1:8000/docs) while the local server is running. No LLM API key is required.

## Architecture

Resume text → input validation and PII/injection sanitization → versioned canonical taxonomy → skill sets and fixed TF-IDF vocabulary → configurable hybrid score and required-skill cap → explainable API response. A separate guarded feedback module provides deterministic advice without sending resume data to a provider. The ranker also supports offline indexed-catalog scoring; the live API accepts a single resume–job pair.

- 100 canonical skills / 252 aliases, with punctuation-aware token boundaries.
- Config-driven scoring: 55% required coverage, 20% preferred coverage, 15% TF-IDF cosine, 10% experience alignment. Below 50% mandatory coverage, score is capped at 55.
- Startup-fitted vocabulary, strict Pydantic validation, health endpoint and OpenAPI.
- Offline feedback, PII redaction, synthetic fairness audits and adversarial regression tests.

## Measured offline benchmark

Frozen synthetic Golden Set: 120 pairs, 12 queries, 4 role families, 24 hard negatives. Labels 0–3; Precision@5 treats grades 2 and 3 as relevant.

| Ranker | Precision@5 | NDCG@10 | Mean hard negatives in top 5 |
| --- | ---: | ---: | ---: |
| Keyword baseline | 0.9500 | 0.9971 | 0.0000 |
| Hybrid matcher | 0.9500 | 0.9991 | 0.0000 |

NDCG@10 improves by about 0.0021; precision is unchanged. Both hybrid gates (0.80 NDCG, 0.75 precision) pass. Four-Fifths impact ratio = 1.000 on a mirrored synthetic cohort (50% selected in each group at score threshold 65). Fresh-grad Precision@5 = 0.85 versus 1.00 for experienced profiles.

Week 5 Windows evidence: **181 tests passed in 33.71 s** (one dependency deprecation warning); all 8 red-team probes passed. These results concern controlled synthetic data, not production hiring outcomes. The Golden Set has not been independently adjudicated. No remote CI success or production p95 latency is claimed.

## Reproduce results

From the Python project directory:

```powershell
python scripts/evaluate_hybrid.py
python scripts/audit_counterfactual_fairness.py
python scripts/run_red_team.py
```

## Documentation

- [Python project and API instructions](resume-matcher-ai/README.md)
- [Model card](MODEL_CARD.md)
- [Changelog](CHANGELOG.md)
- [Rollback runbook](RUNBOOK.md) (proposed operational design, not a deployed flag)
- [Recording guide](resume-matcher-ai/docs/release-demo.md)
- [Golden Set manifest](resume-matcher-ai/data/evaluation/golden_eval_v1.manifest.json)
- [Benchmark evidence](resume-matcher-ai/data/evaluation/benchmark_results.json)
- [Red-team log](resume-matcher-ai/docs/week5-red-team-resolution.md)

## Safe-use limits

Use fictional resumes for demos and human review for every actual employment decision. Unknown skills, sparse profiles, non-English text, unverifiable self-reported skills, and obfuscated attacks remain limitations. Production deployment requires independent fairness validation, gateway body/rate limits, authentication, monitoring, and a tested rollback mechanism. Do not commit real credentials or applicant PII.
