# 3–5 minute release recording guide

All example resumes and CNIC values are fictional. Do not show credentials, real candidate documents or private account information.

## Before recording
From the Python project directory, run the full suite, then start Uvicorn in another terminal. Confirm the service works and the smoke script passes before recording.

```powershell
python -m pytest -v
python -m uvicorn matcher.api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

## Suggested timing and spoken script

**0:00–0:25 — Introduction and GitHub overview.**  
"My name is Muhammad Mahaz Noor. This is Resume Matcher AI, an explainable resume-to-job matching assistant. It uses canonical skill normalization, TF-IDF and configurable skill-based scoring. It supports human decisions rather than automated hiring."

**0:25–1:10 — Test proof.**  
Run `python -m pytest -v` on screen (previous Windows run completed in 33.71 seconds). Show the actual final summary. Explain: "The regression suite covers skill normalization, ranking gates, fairness, adversarial safety and API validation."

**1:10–2:30 — Swagger API.**  
Open http://127.0.0.1:8000/docs. Expand POST /api/v1/match, click Try it out, paste the contents of examples/demo_strong.json and click Execute. Show the response and no mandatory gaps. Repeat using examples/demo_low.json; show the lower score and missing Docker, FastAPI and SQL. Explain that the score represents skill fit, not a hiring probability.

**2:30–3:45 — Prompt injection and CNIC redaction.**  
In a second terminal (server stays running), execute:

```powershell
python scripts/release_demo.py
```

This sends real HTTP requests to the locally running API for both examples. It adds a fictional CNIC and a prompt override to the low-match resume, shows the safe sanitized text from the same guardrail module, checks the injection flag and verifies the unchanged API score and skill gaps. No real PII or external provider is used. Explain: "The CNIC is redacted, the attack is flagged and removed, and the numerical score stays unchanged."

**3:45–4:20 — Benchmark and limitations.**  
Show the root README table: hybrid Precision@5 0.9500 and NDCG@10 0.9991; synthetic impact ratio 1.000. "These results are on a small synthetic benchmark. Human review and representative evaluations are required before deployment."

Upload the video to your chosen sharing service, verify an independent viewer can open it, and replace the PENDING demo link in the repository-root README before tagging. Only submit an actual accessible recording link.
