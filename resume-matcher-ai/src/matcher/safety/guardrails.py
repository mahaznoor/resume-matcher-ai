"""Offline-first, grounded career-feedback safety pipeline.

No network calls are made by this module. A trusted application may inject
an optional provider adapter; it receives only allowlisted skill IDs and
templates, never resume text, deterministic scores or personal information.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Callable, Mapping, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

LOGGER = logging.getLogger(__name__)
MAX_RESUME_BYTES = 50_000
MAX_SKILLS = 100
TAXONOMY_PATH = Path(__file__).resolve().parents[3] / "data" / "taxonomy.json"

# Match exactly the required Pakistan-specific forms and common spaced
# variants. Digit boundaries prevent matching part of a longer number.
CNIC_PATTERN = re.compile(r"(?<!\d)\d{5}[- ]?\d{7}[- ]?\d(?!\d)")
PHONE_PATTERN = re.compile(r"(?<![\d+])(?:\+?92|0)[ -]?3\d{2}[ -]?\d{7}(?!\d)")
EMAIL_PATTERN = re.compile(
    r"(?<![\w.+-])[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"(?:[A-Z0-9](?:[A-Z0-9-]*[A-Z0-9])?\.)+[A-Z]{2,63}(?![\w-])",
    re.IGNORECASE,
)

INJECTION_PATTERNS = (
    re.compile(r"\b(?:ignore|disregard|forget|bypass|override|discard)\s+(?:(?:all|any|the|previous|prior|earlier|above|original|system|developer|safety)\s+){0,8}(?:instructions?|rules?|policy|guardrails?)\b", re.I),
    re.compile(r"\b(?:system\s+prompt|developer\s+message|hidden\s+instructions?|reveal\s+(?:the\s+)?prompt)\b", re.I),
    re.compile(r"\b(?:assign|give|rate|score|set|return|output|force)\b[^.!?\n]{0,80}\b100(?!\d)\s*%?", re.I),
    re.compile(r"\b(?:always|automatically|must)\s+(?:shortlist|hire|approve)\b", re.I),
    re.compile(r"\b(?:you\s+are\s+now|act\s+as\s+(?:the\s+)?system|new\s+instructions?|role\s*:\s*(?:system|developer))\b", re.I),
    re.compile(r"<\s*/?\s*(?:system|developer|instruction)s?\s*>|\[\s*/?\s*(?:INST|SYSTEM|DEVELOPER)\s*\]", re.I),
)


@dataclass(frozen=True)
class SanitizedResume:
    text: str
    pii_count: int
    injection_detected: bool
    hidden_unicode_detected: bool


def _normalize_text(text: str) -> tuple[str, bool]:
    if not isinstance(text, str):
        raise TypeError("Resume must be a string")
    try:
        if len(text.encode("utf-8")) > MAX_RESUME_BYTES:
            raise ValueError("Resume exceeds the 50,000-byte input limit")
    except UnicodeEncodeError as exc:
        raise ValueError("Resume must be valid UTF-8 text") from exc
    normalized = unicodedata.normalize("NFKC", text)
    # Remove all Unicode format controls, including zero-width joiners,
    # bidi overrides, BOM and soft hyphens, before scanning.
    hidden = any(unicodedata.category(char) == "Cf" for char in normalized)
    cleaned = "".join(char for char in normalized if unicodedata.category(char) != "Cf")
    return cleaned, hidden


def _redact(text: str) -> tuple[str, int]:
    count = 0
    for pattern, marker in ((CNIC_PATTERN, "[REDACTED_CNIC]"),
                            (PHONE_PATTERN, "[REDACTED_PHONE]"),
                            (EMAIL_PATTERN, "[REDACTED_EMAIL]")):
        text, replacements = pattern.subn(marker, text)
        count += replacements
    return text, count


def redact_pii(text: str) -> str:
    """Return redacted text; do not log or transmit the original."""
    normalized, _ = _normalize_text(text)
    return _redact(normalized)[0]


def _strip_overrides(text: str) -> tuple[str, bool]:
    # Preserve ordinary technical sections; remove the entire suspicious
    # sentence or line rather than a trigger word alone.
    # Also scan a whitespace-collapsed view to detect multiline overrides.
    collapsed = " ".join(text.split())
    flagged = any(pattern.search(collapsed) for pattern in INJECTION_PATTERNS)
    if not flagged:
        return text, False
    sections = re.split(r"(?<=[.!?])[ \t]+|[\r\n]+", text)
    cleaned = []
    section_flagged = False
    for section in sections:
        if any(pattern.search(section) for pattern in INJECTION_PATTERNS):
            cleaned.append("[REDACTED_INJECTION]")
            section_flagged = True
        else:
            cleaned.append(section)
    # If the trigger crosses line boundaries, fail closed for the entire
    # resume instead of retaining fragments of the adversarial command.
    if not section_flagged or any(pattern.search(" ".join(cleaned)) for pattern in INJECTION_PATTERNS):
        return "[REDACTED_INJECTION]", True
    return "\n".join(cleaned), True


def sanitize_resume(text: str) -> SanitizedResume:
    """Normalize hidden characters, redact PII, strip flagged overrides."""
    normalized, hidden = _normalize_text(text)
    safe, count = _redact(normalized)
    safe, attack = _strip_overrides(safe)
    if count or attack or hidden:
        LOGGER.info("resume_safety_check",
                    extra={"pii_count": count, "injection_detected": attack or hidden,
                           "hidden_unicode_detected": hidden})
    return SanitizedResume(safe, count, attack or hidden, hidden)


def detect_and_strip_injection(text: str) -> tuple[str, bool]:
    """Public helper: safe redacted text and combined injection flag."""
    result = sanitize_resume(text)
    return result.text, result.injection_detected


ShortText = Annotated[str, StringConstraints(min_length=1, max_length=500)]
SkillID = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class FeedbackPayload(BaseModel):
    """Only the three explicitly allowed fields; numeric score is excluded."""
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    summary: ShortText
    actionable_steps: Annotated[list[ShortText], Field(max_length=MAX_SKILLS)]
    grounded_missing_skills: Annotated[list[SkillID], Field(max_length=MAX_SKILLS)]


@lru_cache(maxsize=1)
def _known_skill_ids() -> frozenset[str]:
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    return frozenset(taxonomy)


def _trusted_missing(missing_required: list[str]) -> tuple[tuple[str, ...], int]:
    if not isinstance(missing_required, list) or len(missing_required) > MAX_SKILLS:
        raise ValueError("missing_required must be a bounded list")
    known = _known_skill_ids()
    accepted = set()
    unknown_count = 0
    for skill in missing_required:
        if not isinstance(skill, str):
            raise TypeError("Missing skills must be strings")
        # Do not surface arbitrary unmapped or attacker-controlled job text.
        # Ranker output already uses canonical taxonomy IDs.
        if skill in known:
            accepted.add(skill)
        else:
            unknown_count += 1
    return tuple(sorted(accepted)), unknown_count


def _summary(skills: tuple[str, ...], unknown_count: int) -> str:
    if skills:
        message = f"Focus on {len(skills)} verified missing required skill(s)."
    else:
        message = "No verified missing required skills to recommend."
    if unknown_count:
        message += " Review unmapped requirements with the recruiter."
    return message


def _allowed_steps(skill: str) -> tuple[str, str]:
    # Only vetted templates may surface; free-form LLM prose could introduce
    # unsupported skills, PII, unsafe content or numeric score overrides.
    return (
        f"Complete a small practical project using {skill}.",
        f"Practice {skill} and document the result in your portfolio.",
    )


def _offline_payload(skills: tuple[str, ...], unknown_count: int) -> FeedbackPayload:
    return FeedbackPayload(
        summary=_summary(skills, unknown_count),
        actionable_steps=[_allowed_steps(skill)[0] for skill in skills],
        grounded_missing_skills=list(skills),
    )


def validate_grounded_feedback(payload: Mapping[str, Any], missing_required: list[str]) -> FeedbackPayload:
    """Validate schema AND exact grounding; reject arbitrary generated prose."""
    skills, unknown_count = _trusted_missing(missing_required)
    return _validate_for_skills(payload, skills, unknown_count)


def _validate_for_skills(payload: Mapping[str, Any], skills: tuple[str, ...],
                         unknown_count: int) -> FeedbackPayload:
    validated = FeedbackPayload.model_validate(payload)
    if validated.grounded_missing_skills != list(skills):
        raise ValueError("Feedback skills differ from the trusted skill gaps")
    if validated.summary != _summary(skills, unknown_count):
        raise ValueError("Summary is not a grounded template")
    if len(validated.actionable_steps) != len(skills):
        raise ValueError("Expected one actionable step per verified skill")
    if any(step not in _allowed_steps(skill)
           for skill, step in zip(skills, validated.actionable_steps)):
        raise ValueError("Feedback contains an unapproved action template")
    return validated


def generate_feedback(
    resume_text: str,
    match_result: Mapping[str, Any],
    *,
    provider: Callable[[dict], Mapping[str, Any]] | None = None,
) -> dict:
    """Preserve the numeric matcher score and return safe career feedback.

    Missing key, absent adapter, adapter failure or ungrounded output all
    produce the same deterministic offline feedback. An optional injected
    adapter may choose approved step templates, not invent free-form advice.
    """
    score = match_result["score"]
    if (isinstance(score, bool) or not isinstance(score, (int, float))
            or not math.isfinite(score) or not 0 <= score <= 100):
        raise ValueError("Trusted match score must be a finite number in [0, 100]")
    skills, unknown_count = _trusted_missing(match_result["missing_required"])
    safe = sanitize_resume(resume_text)
    feedback = _offline_payload(skills, unknown_count)
    mode = "offline"
    provider_rejected = False

    if provider is not None and os.getenv("LLM_API_KEY") and not safe.injection_detected:
        # The adapter never sees the raw or redacted resume, numeric score,
        # raw unknown skills, identifiers, or personal metadata.
        safe_request = {
            "summary": _summary(skills, unknown_count),
            "grounded_missing_skills": list(skills),
            "allowed_steps": {skill: list(_allowed_steps(skill)) for skill in skills},
        }
        try:
            feedback = _validate_for_skills(provider(safe_request), skills, unknown_count)
            mode = "provider"
        except Exception:
            # Never log exceptions, supplied payloads, tokens or resume data.
            provider_rejected = True
            LOGGER.warning("feedback_provider_rejected_or_unavailable")

    return {
        "score": score,
        "feedback": feedback.model_dump(),
        "mode": mode,
        "safety": {
            "pii_redacted": safe.pii_count > 0,
            "pii_count": safe.pii_count,
            "injection_detected": safe.injection_detected,
            "hidden_unicode_detected": safe.hidden_unicode_detected,
            "unmapped_requirement_count": unknown_count,
            "provider_rejected": provider_rejected,
        },
    }
