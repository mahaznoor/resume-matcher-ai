"""Strict, bounded Pydantic v2 API contracts."""
from __future__ import annotations

from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

MAX_RESUME_BYTES = 50_000
MAX_SKILLS = 100
MAX_SKILL_LENGTH = 100
MAX_JOB_TITLE_LENGTH = 200
MAX_EXPERIENCE_YEARS = 60.0

Skill = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_SKILL_LENGTH)]
Resume = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_RESUME_BYTES)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_JOB_TITLE_LENGTH)]


class MatchRequest(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        json_schema_extra={"example": {
            "candidate_resume": "BSCS grad skilled in Python, SQL, FastAPI, Git. Built a REST API project.",
            "candidate_years_exp": 1.5,
            "job_title": "Junior AI Engineer",
            "required_skills": ["python", "fastapi", "sql", "docker"],
            "preferred_skills": ["pytest", "redis"],
        }},
    )

    candidate_resume: Resume
    candidate_years_exp: Annotated[float, Field(ge=0, le=MAX_EXPERIENCE_YEARS, allow_inf_nan=False)]
    job_title: Title
    required_skills: Annotated[list[Skill], Field(max_length=MAX_SKILLS)]
    preferred_skills: Annotated[list[Skill], Field(max_length=MAX_SKILLS)]

    @field_validator("candidate_resume", mode="before")
    @classmethod
    def resume_byte_limit(cls, value):
        if isinstance(value, str):
            try:
                size = len(value.encode("utf-8"))
            except UnicodeEncodeError as exc:
                raise ValueError("Resume must be valid UTF-8 text") from exc
            if size > MAX_RESUME_BYTES:
                raise ValueError(f"Resume must not exceed {MAX_RESUME_BYTES} UTF-8 bytes")
        return value

    @model_validator(mode="after")
    def combined_skill_limit(self):
        if len(self.required_skills) + len(self.preferred_skills) > MAX_SKILLS:
            raise ValueError(f"Combined required and preferred list must not exceed {MAX_SKILLS} skills")
        return self


class MatchResponse(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    score: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
    matched_required: list[str]
    missing_required: list[str]
    model_version: str
    latency_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    request_id: Annotated[str, StringConstraints(pattern=r"^req_[0-9a-f]{16}$")]


class HealthResponse(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    status: str
    model_version: str
