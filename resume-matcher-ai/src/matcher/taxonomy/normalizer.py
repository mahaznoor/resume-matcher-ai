"""Deterministic skill extraction using a versioned, token-safe alias taxonomy."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

TAXONOMY_PATH = Path(__file__).resolve().parents[3] / "data" / "taxonomy.json"


class SkillExtraction(TypedDict):
    canonical_skills: list[str]
    matched_aliases: dict[str, list[str]]


def _alias_key(value: str) -> str:
    """Ignore case and repeated whitespace, but preserve meaningful punctuation."""
    return " ".join(value.casefold().split())


@lru_cache(maxsize=1)
def _load_matcher() -> tuple[dict[str, str], re.Pattern[str]]:
    """Validate the taxonomy and compile one regex per process."""
    data = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data:
        raise ValueError("Taxonomy must be a non-empty JSON object")
    alias_to_skill: dict[str, str] = {}
    for canonical, aliases in data.items():
        if not isinstance(canonical, str) or not canonical.strip():
            raise ValueError("Canonical skill IDs must be non-empty strings")
        if canonical != _alias_key(canonical):
            raise ValueError(f"Canonical ID must be normalized: {canonical!r}")
        if not isinstance(aliases, list) or not aliases:
            raise ValueError(f"Missing aliases for {canonical!r}")
        for alias in aliases:
            if not isinstance(alias, str) or not alias.strip():
                raise ValueError(f"Invalid alias for {canonical!r}")
            key = _alias_key(alias)
            previous = alias_to_skill.setdefault(key, canonical)
            if previous != canonical:
                raise ValueError(f"Alias collision: {key!r} ({previous}, {canonical})")

    # Longest alternatives first: React Native beats React, SQL Server beats SQL.
    # Escaping protects literal punctuation in C++, C#, .NET and Node.js.
    aliases = sorted(alias_to_skill, key=lambda item: (-len(item), item))
    alternatives = "|".join(
        r"\s+".join(re.escape(token) for token in alias.split(" "))
        for alias in aliases
    )
    # Unicode-aware word boundaries, extended for code punctuation.
    # Unlike a plain \b, this works with C++ and .NET. A trailing sentence
    # period is allowed, but not a dotted identifier such as Node.jsx.
    pattern = re.compile(
        rf"(?<![\w+#.])(?:{alternatives})(?![\w+#]|\.[\w+#])",
        re.IGNORECASE,
    )
    return alias_to_skill, pattern


def extract_skills(text: str) -> dict:
    """Return sorted unique IDs and exact raw aliases grouped by canonical ID.

    Repeated identical raw mentions are deduplicated; different spellings/case
    are kept in first-seen order for attribution. No fuzzy inference is used.
    Empty or whitespace-only input returns two empty collections.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not text.strip():
        return {"canonical_skills": [], "matched_aliases": {}}

    alias_to_skill, pattern = _load_matcher()
    found: dict[str, list[str]] = {}
    seen: dict[str, set[str]] = {}
    for match in pattern.finditer(text):
        raw = match.group(0)
        canonical = alias_to_skill.get(_alias_key(raw))
        if canonical is None:
            # Unicode case matching can recognize a character outside the
            # explicitly configured alias set. Do not invent a skill.
            continue
        originals = seen.setdefault(canonical, set())
        if raw not in originals:
            originals.add(raw)
            found.setdefault(canonical, []).append(raw)

    canonical_skills = sorted(found)
    result: SkillExtraction = {
        "canonical_skills": canonical_skills,
        "matched_aliases": {canonical: found[canonical] for canonical in canonical_skills},
    }
    return result
