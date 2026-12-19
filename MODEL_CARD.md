# Model Card — hybrid-v1.0

Release: v1.0.0 | Status: educational decision-support prototype | Author: Muhammad Mahaz Noor

## Model details
The CPU-only matcher uses rule-based canonical skill coverage plus TF-IDF cosine similarity over a startup-fitted synthetic job catalog and bounded experience alignment. Weights are 0.55 mandatory, 0.20 preferred, 0.15 cosine, 0.10 experience; below 50% mandatory coverage, the score is capped at 55. The ad-hoc API has no job experience minimum in its request schema, so experience is treated as unspecified rather than inventing a requirement. The model reports a skill-fit score, not a probability of hire.

## Data and evaluation provenance
All fixtures are synthetic. Seed 42 generates 300 fictional candidate records, 60 jobs and 1,200 application outcomes from January–June 2026. No real applicant records or demographic data are required. TF-IDF is fit on synthetic job documents, not Golden Set labels. The Golden evaluation file contains 120 graded pairs across 12 queries and four role families, including 24 hard negatives. SHA-256 is recorded in the manifest; labels were authored before evaluation but have not been independently reviewed for inter-rater agreement. The Week 1 chronological split plan is Jan–Apr train, May validation, Jun test for any future outcome-trained model. This release uses configured ranking, not a learned hiring-outcome classifier.

## Intended use and exclusions
Intended: human-reviewed ranking, explainable skill-fit and skill-gap guidance for career development. Never use for autonomous shortlist rejection, hiring decisions, hiring probability prediction, demographic inference, eligibility decisions or punitive screening. Names, gender, age, city stereotypes and university identity are not scoring features. Human reviewers must verify skill evidence and allow corrections. Use synthetic examples for testing and demos.

## Measured offline results

| Metric | Result | Release gate |
| --- | ---: | ---: |
| Hybrid Precision@5 | 0.9500 | >= 0.75 |
| Hybrid NDCG@10 | 0.9991 | >= 0.80 |
| Keyword Precision@5 | 0.9500 | comparison |
| Keyword NDCG@10 | 0.9971 | comparison |
| Synthetic Four-Fifths ratio | 1.000 | >= 0.80 |
| Fresh-grad Precision@5 | 0.8500 | monitored |
| Experienced Precision@5 | 1.0000 | monitored |
| Red-team probes | 8/8 passed | 8/8 |
| Windows pytest | 181 passed (33.71 s; one dependency warning) | all pass |

Evidence: [benchmark JSON](resume-matcher-ai/data/evaluation/benchmark_results.json), [manifest](resume-matcher-ai/data/evaluation/golden_eval_v1.manifest.json), [evaluation and audit methods](resume-matcher-ai/docs/week5-evaluation-gates.md), [red-team report](resume-matcher-ai/data/evaluation/red_team_results.json).

The audit contains 20 records (10 paired technical profiles across two synthetic groups); both selection rates are 0.500 at a threshold of 65. Counterfactual swaps gave equal scores of 61.4. This is a controlled invariance check, not evidence of representative group fairness. The small near-saturated benchmark does not establish real-world generalization, and the numerical improvement over the baseline is modest.

## Failure modes and guardrails
Sparse/fresh-grad profiles, niche aliases, non-English resumes, unsupported self-reported skill claims and hidden document content may lead to reduced or misleading scores. Explicit missing required skills remain visible. The API rejects oversized input; it sanitizes supported CNIC/phone/email patterns and strips common prompt overrides before extracting skills. Optional feedback providers receive only approved canonical gaps and vetted action templates; schema validation prevents numeric score changes. Mock timeouts and invalid JSON trigger deterministic offline feedback. No claim of exhaustive PII detection, document parsing, real provider reliability or production security is made.

## Proposed production monitoring
- Unknown required/preferred skill rate >15% over 24 h (unmapped requirement entries / all requirement entries; review taxonomy).
- Score PSI >0.20 over a daily window versus a frozen reference distribution using fixed score bins, smoothed to handle zero counts; investigate distribution shifts.
- p95 end-to-end API latency >200 ms for five minutes; investigate service health and switch to fallback if appropriate.

Monitor aggregate counts only; do not log raw resumes. Alert thresholds are proposed, not deployed. Production readiness requires independent review, representative testing, accessibility review, gateway controls and rehearsal of rollback.
