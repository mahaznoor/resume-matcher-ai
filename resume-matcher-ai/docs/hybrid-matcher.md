# Week 3 Task 1 — Explainable Hybrid Matcher

## Scoring contract

The CPU-only ranker reads weights and guardrail settings from
`config/hybrid_ranker.json`. On a job-catalog update, it normalizes skills and
fits one cached TF-IDF index with unigrams and bigrams. Candidate queries
transform their technical text against the existing index.

Final score = 100 × (0.55 mandatory coverage + 0.20 preferred coverage +
0.15 TF-IDF cosine similarity + 0.10 experience alignment). A mandatory
coverage below 0.50 caps the score at 55.0. Coverage is a fraction of unique
canonical requirements. Preferred requirements that duplicate mandatory ones
are excluded. An empty mandatory set is satisfied by definition; empty
preferred sets contribute zero. An entirely empty job or candidate technical
record produces zero.

Experience alignment is min(candidate years / required years, 1); no minimum
means full alignment and a missing candidate experience value earns zero when
a positive minimum exists. Nonfinite and negative experience are invalid.

The API returns `score`, matched/missing required and preferred skills,
weighted `score_breakdown`, unweighted `component_scores` (0–100),
`uncapped_score`, `cap_applied`, `model_version`, and an upskilling tip.
The score represents skill fit rather than probability of hire.

Unmapped mandatory requirements are retained as missing rather than silently
discarded. Equal scores are sorted by job ID. Names, city, age, gender,
university and raw resume text are not fed automatically into the index.
The upstream API must sanitize free-form resume content into
`technical_text` containing only job-relevant technical evidence. The
Week 2 taxonomy's lexical matching cannot always disambiguate short
standalone words. TF-IDF models lexical similarity, not deep semantic meaning.

## Run on Windows / Linux from the project root

```powershell
python -m pip install -r requirements.txt
python -m pytest -v
python scripts/evaluate_hybrid.py --output data/evaluation/benchmark_results.json
```

The new tests are also collectable by Python's unittest runner.

## Frozen evaluation protocol

`data/evaluation/golden_eval_v1.jsonl` contains 120 distinct synthetic
candidate-job pairs, 12 candidate queries, 40 jobs and 4 role families
(30 pairs each). There are 24 hard negatives (20%), 40 fresh-graduate pairs,
80 experienced pairs, 90 short-resume and 30 long-resume pairs.
Short means at most 100 words. Fresh graduate means at most one year of
experience. The short entry-level project profiles include limited experience
and narrow skill sets.

Actual labels: grade 3 = 45, grade 2 = 23, grade 1 = 22, grade 0 = 30.
These counts differ from the original target distribution because editorial
labels were authored rather than forced into quotas. The labels are provisional
synthetic judgments based on the Week 2 rubric, not independently adjudicated
human annotations. The proposed 85% reviewer agreement remains unverified.
All labels were authored and frozen before the first score run; the benchmark
was not used to tune scoring weights. The manifest records the SHA-256 of the
exact JSONL bytes; evaluation refuses a changed file. Keep final holdout
untouched and use a distinct development set for future tuning.

The keyword baseline uses the same canonical skill extraction and unweighted
job-skill overlap without text, experience or the guardrail. Both methods rank
the identical 10 jobs for each candidate, with stable job-ID tie-breaking.
Precision@5 considers grades 2 and 3 relevant. NDCG@10 uses gains 2^grade − 1
and log-discounted ranking. Metrics are macro averages across 12 queries.
The script reports role, experience, resume-length slices and hard negatives
in the top 5.

## Recorded comparison (scikit-learn 1.8.0, Python 3.12)

| Method | Precision@5 | NDCG@10 |
| --- | ---: | ---: |
| Keyword baseline | 0.9500 | 0.9971 |
| Hybrid matcher | 0.9500 | 0.9991 |

P@5 is unchanged and NDCG@10 improves by 0.0020 (absolute, rounded).
Both methods have zero hard negatives in their top five in this synthetic set.
The data slice slightly decreases in NDCG, so the gain is not universal.
The small, synthetic, near-saturated benchmark does not establish real-world
superiority or fairness; harder independently reviewed evaluation is needed.
Rerun the script with the pinned project dependency versions before submitting
and use your actual local numbers in the PR.

## Files

- `config/hybrid_ranker.json` — external weights and TF-IDF settings
- `src/matcher/ranking/hybrid_matcher.py` — index, scoring and explainability
- `data/evaluation/golden_eval_v1.jsonl` — frozen pair judgments
- `data/evaluation/golden_eval_v1.manifest.json` — checksum and composition
- `scripts/evaluate_hybrid.py` — deterministic offline evaluation
- `data/evaluation/benchmark_results.json` — machine-readable results and slices
- `tests/test_hybrid_matcher.py` — 29 new unit tests
