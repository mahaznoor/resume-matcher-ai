"""FastAPI microservice for the explainable hybrid matcher."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from matcher.api.schemas import HealthResponse, MatchRequest, MatchResponse
from matcher.ranking.hybrid_matcher import DEFAULT_CONFIG, PROJECT_ROOT, HybridMatcher
from matcher.taxonomy.normalizer import extract_skills
from matcher.safety.guardrails import sanitize_resume

DEFAULT_CATALOG = PROJECT_ROOT / "data" / "synthetic" / "jobs.jsonl"


def create_app(catalog_path: str | Path = DEFAULT_CATALOG,
               config_path: str | Path = DEFAULT_CONFIG) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        # Warm the versioned normalizer and fit the vocabulary exactly once
        # per application startup on the synthetic catalog (not the holdout).
        if extract_skills("Python")["canonical_skills"] != ["python"]:
            raise RuntimeError("Skill taxonomy failed startup validation")
        raw = Path(catalog_path).read_text(encoding="utf-8")
        jobs = [json.loads(line) for line in raw.splitlines() if line.strip()]
        if not jobs:
            raise RuntimeError("Job catalog is empty")
        matcher = HybridMatcher(jobs, config_path)
        if matcher.job_vectors is None:
            raise RuntimeError("Job catalog has no usable TF-IDF vocabulary")
        application.state.matcher = matcher
        try:
            yield
        finally:
            application.state.matcher = None

    app = FastAPI(
        title="Resume Matcher AI",
        version="1.0.0",
        description="Explainable skill matching; scores indicate skills fit, not hiring probability.",
        lifespan=lifespan,
    )

    def get_matcher(request: Request) -> HybridMatcher:
        matcher = getattr(request.app.state, "matcher", None)
        if matcher is None:
            raise HTTPException(status_code=503, detail="Matcher is not ready")
        return matcher

    @app.exception_handler(RequestValidationError)
    async def safe_validation_error(request: Request, exc: RequestValidationError):
        # Default validation errors can echo entire invalid resumes. Keep only
        # field locations and machine-readable error categories, not values.
        safe_errors = [{"loc": list(error["loc"]), "type": error["type"],
                        "msg": error["msg"]} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": safe_errors})

    @app.get("/healthz", response_model=HealthResponse)
    def health(request: Request) -> HealthResponse:
        matcher = get_matcher(request)
        return HealthResponse(status="ok", model_version=matcher.config["model_version"])

    @app.post("/api/v1/match", response_model=MatchResponse)
    def match(payload: MatchRequest, request: Request) -> MatchResponse:
        start = perf_counter()
        matcher = get_matcher(request)
        # Privacy boundary: read the resume only to extract canonical skills.
        # Never feed user prose, job title or demographic details to TF-IDF.
        # Remove detected directives and PII before lexical skill extraction;
        # otherwise injected skill names could inflate deterministic coverage.
        safe_resume = sanitize_resume(payload.candidate_resume)
        skills = extract_skills(safe_resume.text)["canonical_skills"]
        candidate = {"raw_skills": skills, "years_exp": payload.candidate_years_exp}
        job = {
            "job_id": "ad_hoc",
            "required_skills": payload.required_skills,
            "preferred_skills": payload.preferred_skills,
            # Contract has no minimum experience requirement; do not invent one.
            "min_years_exp": None,
        }
        result = matcher.score_external(candidate, job)
        return MatchResponse(
            score=round(result["score"], 1),
            matched_required=result["matched_required"],
            missing_required=result["missing_required"],
            model_version=result["model_version"],
            latency_ms=round((perf_counter() - start) * 1000, 3),
            request_id="req_" + uuid4().hex[:16],
        )

    return app


app = create_app()
