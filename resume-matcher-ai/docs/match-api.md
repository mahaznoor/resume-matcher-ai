# Week 3 Task 3 — FastAPI Microservice

## Architecture and startup

FastAPI's lifespan loads the versioned skill taxonomy and hybrid matcher
once per application process. TF-IDF fits on the Week 1 synthetic job
catalog, not on the frozen Golden evaluation holdout. The ad-hoc
`score_external` method transforms the request's candidate and job documents
with the fitted vocabulary. It never fits again or mutates the catalog.

`GET /healthz` returns model version and health after successful startup.
Requests made before initialization return HTTP 503. Missing or invalid
startup data fails closed. The service is CPU-only.

`POST /api/v1/match` strictly validates the request using Pydantic v2:

- Resume: nonempty valid UTF-8 text, at most 50,000 bytes.
- Candidate experience: finite number between 0 and 60 years.
- Nonempty job title: at most 200 characters.
- A combined maximum of 100 supplied required/preferred skill entries, each
  a nonempty string of up to 100 characters. Duplicate entries count toward
  the input limit and are deduplicated by the matcher.
- Unknown request fields, wrong types, invalid or missing fields, and
  oversized inputs produce HTTP 422. Validation errors omit input values.

The request contract does not contain a job experience minimum; the existing
ranker therefore treats the experience requirement as unspecified. The
service extracts canonical skills rather than vectorizing free-form resumes
or job titles, so this endpoint uses skill-only text similarity and excludes
direct demographic fields from scoring. Unknown job skills remain visible as
`unmapped:` requirements. This is not a full PII-redaction or context-aware
skill-verification solution. A production service additionally needs
authentication, TLS, request-body limits at its gateway, rate limiting,
and independent fairness review. Scores indicate skill fit, not hiring
probability or automated hiring decisions.

The response includes bounded score, sorted matched/missing required skills,
model version, scoring-handler latency in milliseconds, and a generated request
ID. Latency excludes network and validation overhead. The model version
matches the versioned hybrid configuration.

## Run locally

From the existing project root (PowerShell):

```powershell
python -m pip install -r requirements.txt
python -m pytest -v
python -m uvicorn matcher.api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for Swagger UI. Select
POST /api/v1/match, click Try it out, and Execute the prefilled example.

From a second PowerShell terminal, in the project root:

```powershell
curl.exe http://127.0.0.1:8000/healthz
curl.exe -X POST http://127.0.0.1:8000/api/v1/match -H "Content-Type: application/json" --data-binary "@examples/match_request.json"
```

On Linux/macOS use `curl` instead of `curl.exe`. The sample request and actual
recorded responses are stored under `examples/`. The illustrative score in
the mission briefing is not a fixed expected score; the real score uses
the existing model and catalog. Request IDs and latency vary between calls.

## Observed verification

Local Uvicorn/curl smoke run (Python 3.12; FastAPI 0.141.1; sklearn 1.8.0):
GET /healthz = 200; POST /api/v1/match = 200; GET /docs = 200;
GET /openapi.json = 200; invalid empty JSON payload = 422.
The sample scored 56.6 and returned the required skill gap docker.

28 additional FastAPI TestClient tests cover valid requests, strict types,
missing fields, case and punctuation aliases, required-skill gaps, health
and OpenAPI, oversized ASCII and multibyte resumes, combined skill bounds,
malformed JSON, request ID uniqueness, capped scores, privacy, and model
reuse. The reuse test blocks fit, fit_transform, and new matcher construction
during requests. The entire 93-test suite passed using unittest locally;
the same tests are collectable using pytest. Rerun with the project's pinned
dependencies before submission.

No production latency percentile or throughput claim is made from a single
local request.
