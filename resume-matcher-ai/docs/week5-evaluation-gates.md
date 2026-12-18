# Week 5 Task 1 — ML Evaluation and Behavioral Release Gates

## Four test categories

- `tests/test_eval_gate.py`: eight offline test gates, including frozen
  Golden Set SHA-256 verification, NDCG@10 >= 0.80, Precision@5 >= 0.75,
  reproducibility, role coverage, and hard negatives.
- `tests/test_behavioral.py`: 14 behavioral tests, including removing
  each required skill from a fully qualified candidate (strictly lower
  score), adding missing skills (nondecreasing), exact name/city/whitespace
  invariance, deduplication, and metadata invariance.
- `tests/test_fairness_guardrail_gates.py`: 11 fairness and guardrail tests.
  An actual matcher scores 10 technical profiles duplicated across two
  synthetic audit groups; group is attached only after scoring.
  Gate requires an impact ratio >= 0.8 with both selected and rejected
  candidates, rejects malformed data, and tests malicious score overrides.
- `tests/test_contract_gate.py`: 12 FastAPI TestClient gates for HTTP
  200/422, byte and skill limits, Swagger/OpenAPI and score invariance
  under supported injection patterns.

45 new tests; total 173 in the authoring environment. All were executed
successfully with unittest. The same tests are collected by pytest.

The API now calls the existing Week 4 sanitizer before extracting skills.
This prevents obvious injection sentences containing missing skill names
from inflating skill coverage. The patch script modifies only the expected
API lines and stops on unexpected local changes; it does not overwrite
other code. Signature-based detection is not universal. If an ambiguous
sentence contains both genuine skills and an injection, conservative
stripping can reduce the score; this is preferable to adding unsupported
evidence and should trigger human review.

The mandatory cap creates possible plateaus below 50% coverage; the strict
monotonicity gate exercises removals from an uncapped, fully matched
profile, and separate tests exercise low-coverage cap behavior. This
does not prove global strict monotonicity for all possible arbitrary text
and skills. Name/city fields are ignored rather than inferred.

## Actual measured results

Frozen data SHA-256 remains unchanged; no labels or weights were altered.

| Model | Precision@5 | NDCG@10 |
| --- | ---: | ---: |
| Keyword baseline | 0.9500 | 0.9971 |
| Hybrid matcher | 0.9500 | 0.9991 |

Both absolute metric thresholds pass. Hard negatives in top five: zero.
The near-saturated, unadjudicated synthetic benchmark is not proof of
real-world ranking quality.

Counterfactual audit: 20 synthetic records, threshold 65.
Group A = 0.500; Group B = 0.500; impact ratio = 1.000; four-fifths = true.
This specifically checks mirrored-profile group invariance, not fairness
of a representative applicant population. All-zero and empty cohorts
have the sandbox-defined ratio of 1.0 but are rejected as release evidence.

## Run locally from project root

```powershell
python scripts/apply_week5_api_guard.py
python scripts/install_ci_gate.py
python -m pytest -v
python scripts/evaluate_hybrid.py
python scripts/audit_counterfactual_fairness.py
```

The workflow installer detects the actual Git top-level directory so the
workflow is placed at `.github/workflows/evaluation-gates.yml`, even
when the Python project is nested. It configures the correct working
directory and pinned dependencies. The workflow runs on pull requests
and manual dispatch. GitHub repository settings must require the workflow's
successful status check to enforce merge blocking; that setting has not
been changed by this package.

The user should rerun pytest with the pinned Windows environment and paste
the actual green output into the PR, or include a sanitized full output
file if the description is too large. Do not misrepresent unittest output
as pytest. No GitHub Actions execution is claimed before the workflow runs
on GitHub.
