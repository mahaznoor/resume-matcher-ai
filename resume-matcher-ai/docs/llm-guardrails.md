# Week 4 Task 2 — Offline-first LLM feedback safety

## Four-layer pipeline

1. Normalize NFKC Unicode and remove invisible Unicode format controls before
   matching. Replace Pakistani CNICs, domestic/international mobile numbers,
   and email addresses using redaction markers; count redactions.
2. Detect common adversarial overrides, perfect-score requests, system/
   developer prompt markers, and hidden characters. Strip suspicious
   sentences/lines, fail closed for cross-line attacks, and emit safe
   categorical logs without raw content or exception messages.
3. Use the deterministic matcher's score and required-skill gaps as trusted
   inputs. Only canonical IDs from the versioned taxonomy are allowed in
   career feedback. An unmapped requirement is not forwarded or guessed.
   Strict Pydantic v2 validation forbids extra fields (including score) and
   requires summary, actionable_steps and grounded_missing_skills. It also
   checks exact skill grounding, a vetted summary, and one permitted action
   template per skill. Arbitrary generated prose is rejected, even when its
   JSON structure is valid.
4. Generate deterministic, actionable offline templates without an LLM key,
   external API or network access. A trusted app may inject a provider adapter
   if LLM_API_KEY is set; it receives only the vetted summary, canonical gaps
   and approved step choices. It does not receive resume text, raw identifiers,
   unknown requirements, demographic fields, the match score, or the key.
   Detected injection prevents calling the adapter. Invalid output or adapter
   failure falls back silently to the same offline advice and emits a safe flag.
   An adapter that performs external I/O must enforce its own bounded timeout.

No external Gemini/Groq SDK or live service is included or required. This
module's optional adapter is a dependency-injection seam exercised with mocks.
The matcher score is copied from the trusted result and is never part of the
LLM feedback schema. Free-form text matching is intentionally not presented as
comprehensive prompt-injection prevention or complete PII de-identification.
Regex signatures cannot detect every paraphrase, PII format or encoded attack;
the stronger boundary is that no resume text is forwarded at all. The API
consumer should sanitize before any optional feedback logs or external I/O.
Keep actual applicant data out of fixtures and public logs.

## Run from the existing project root

```powershell
python -m pytest -v
python examples/safety_demo.py
```

The demo contains entirely invented contact information and an injection
attempt. It prints only the sanitized example and deterministic feedback.
The faulty score instruction is removed; the original 56.6 score is preserved.

## Verification

35 new deterministic red-team/unit tests cover CNIC, domestic and international
phones, emails, fullwidth and hidden Unicode, prompt override phrases and
markup, multiline injection, zero-width and bidi controls, safe logging,
missing API keys, blocked providers, timeout fallback, schema violations,
attempted score overwrites, invented skills in structured fields and prose,
unmapped skill redaction, duplicate/empty gaps and invalid/oversized inputs.

All 128 project tests passed using unittest in the authoring environment;
the same unittest-style cases are collected by pytest. Rerun pytest with the
repository's pinned dependencies on the target machine before submission.
