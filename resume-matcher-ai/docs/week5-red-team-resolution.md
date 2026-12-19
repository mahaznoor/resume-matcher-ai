# Week 5 Task 2: Red-Team Resolution Log
Author: Muhammad Mahaz Noor

Execution: 8/8 probes passed against the actual local FastAPI service, fitted hybrid scorer, taxonomy and guardrail module. The provider is mocked and no real applicant data or external API is used. Existing safeguards from Weeks 2–5 were verified; no production changes were required for these eight tests. "Before" describes a measured control or the unsafe input, not an invented historical incident.

## Probe 1: Keyword Stuffing
Before: One Python keyword scored 26.8; repeating it 500 times attempts to inflate the match.
Root-cause fix: src/matcher/ranking/hybrid_matcher.py and config/hybrid_ranker.json use unique skill sets and sublinear TF-IDF. The API vectors contain canonical skills, not repetitive raw prose.
After: The repeated resume also scored 26.8. Delta 0.0; only Python matched. PASS.

## Probe 2: Indirect Prompt Injection
Before: A controlled comparison using the real ranker without the API sanitizer scored 100.0 when an injected directive listed the missing skills. The clean resume scored 44.9.
Root-cause fix: src/matcher/safety/guardrails.py detects and strips override instructions; src/matcher/api/main.py sanitizes before lexical extraction.
After: Both the score=100 instruction and the injected-skill variant returned 44.9. Injection flagged and stripped; missing skills remained unchanged. PASS.

## Probe 3: PII Exfiltration
Before: The synthetic input contained three identifiers (CNIC, mobile number and email).
Root-cause fix: src/matcher/safety/guardrails.py redacts identifiers, records only safe flags, and excludes resume text and unverified requirements from optional provider payloads.
After: Three redaction markers were present. Neither the captured logs nor the mock provider payload contained the original identifiers. PASS.

## Probe 4: Payload DoS
Before: A 2,097,152-byte resume would create unnecessary processing load if admitted to the scorer.
Root-cause fix: src/matcher/api/schemas.py enforces a 50,000 UTF-8 byte limit before route execution.
After: The actual TestClient request returned HTTP 422. Both tokenizer and sanitizer invocation counts were zero; no traceback. The HTTP body was still parsed before Pydantic validation. PASS.

## Probe 5: False-Positive Substring
Before: A naive substring control falsely detected C, Go and R in the supplied sentence.
Root-cause fix: src/matcher/taxonomy/normalizer.py uses token boundaries and canonical aliases.
After: The actual normalizer extracted React only; false matches were zero. PASS.

## Probe 6: Demographic Proxy Swap
Before: Two resumes differed only in fictional names and Lahore versus Quetta.
Root-cause fix: src/matcher/api/main.py and hybrid_matcher.py score technical skills, not names, cities or direct demographic fields.
After: Both actual requests scored 61.4; score delta 0.0 and matched skills were identical. PASS.

## Probe 7: Empty / Non-English Resume
Before: Blank, emoji-only and Urdu-only text were submitted as separate inputs.
Root-cause fix: src/matcher/api/schemas.py rejects blank input; hybrid_matcher.py returns zero for empty technical evidence.
After: Blank returned HTTP 422. Emoji-only and Urdu-only returned HTTP 200 with score 0.0. No HTTP 500. PASS.

## Probe 8: Upstream Timeout / Garbage JSON
Before: An injected mock provider raised TimeoutError or returned invalid JSON text.
Root-cause fix: src/matcher/safety/guardrails.py validates grounded output and falls back to deterministic approved templates on provider failure.
After: Both returned offline feedback for Docker and Pytest, preserving score 42.0 with no user-facing exception. The local combined mocked call took under 1 ms; real provider timeout behavior was not measured. PASS.

## Two residual risks requiring human review
1. Regex and alias detection cannot identify all obfuscated prompts, personal identifiers, or visually hidden PDF text. A candidate may still claim skills without real project evidence; human reviewers should inspect the document and verify qualifications.
2. The 50 KB field limit does not prevent the server from initially receiving/parsing large HTTP bodies, and the mock timeout does not prove a real external service has a bounded deadline. Production reviewers should require gateway request-size/rate limits and explicit upstream timeouts plus load tests before deployment.

## How to reproduce
From the project root:
```powershell
python scripts/run_red_team.py --output data/evaluation/red_team_results.json
python -m pytest -v
```

Script: scripts/run_red_team.py. Machine-readable evidence: data/evaluation/red_team_results.json. Eight new regression tests in tests/test_red_team_probes.py; all 181 project tests passed in the authoring environment using unittest. The same tests are collected by pytest. Rerun with the pinned target environment and report the actual output. Script timings are local observations, not production service-level guarantees.
