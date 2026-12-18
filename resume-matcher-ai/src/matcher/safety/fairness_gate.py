"""Small, deterministic four-fifths audit helper; no protected inputs in ranking."""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Iterable, Mapping


def evaluate_fairness(records: Iterable[Mapping], threshold: float) -> dict:
    """Compute rounded selection rates and the minimum/maximum rate ratio.

    Empty/all-zero cohorts return the specified ratio of 1.0; callers must
    separately reject such cohorts as insufficient evidence for a release gate.
    """
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold):
        raise ValueError("Threshold must be a finite number")
    counts = defaultdict(lambda: [0, 0])
    for row in records:
        if not isinstance(row, Mapping):
            raise ValueError("Audit record must be a mapping")
        group, score = row.get("group"), row.get("score")
        if not isinstance(group, str) or not group.strip():
            raise ValueError("Audit group must be a nonempty string")
        if (isinstance(score, bool) or not isinstance(score, (int, float))
                or not math.isfinite(score) or not 0 <= score <= 100):
            raise ValueError("Audit score must be a finite number in [0, 100]")
        counts[group][0] += 1
        counts[group][1] += score >= threshold
    rates = {group: round(selected / total, 3)
             for group, (total, selected) in sorted(counts.items())}
    high = max(rates.values(), default=0.0)
    low = min(rates.values(), default=0.0)
    ratio = round(low / high, 3) if high > 0 else 1.0
    return {"selection_rates": rates, "impact_ratio": ratio,
            "passes_four_fifths": ratio >= 0.8}
