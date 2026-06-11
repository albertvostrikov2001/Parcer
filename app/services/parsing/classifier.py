"""Rule-based message classifier.

Scores text against per-category keyword dictionaries and returns the best
category plus matched keywords. Designed so an ML/LLM classifier can later be
dropped in behind the same ``classify`` interface without touching callers.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.utils.text import to_lower

DEFAULT_CATEGORY = "другое"


@dataclass
class CategoryRule:
    name: str
    keywords: list[str]
    score_weight: float = 1.0
    enabled: bool = True


@dataclass
class Classification:
    category: str
    score: float
    matched_keywords: list[str] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)


def classify(text: str | None, rules: list[CategoryRule]) -> Classification:
    low = to_lower(text)
    scores: dict[str, float] = {}
    matched_map: dict[str, list[str]] = {}

    for rule in rules:
        if not rule.enabled or not rule.keywords:
            continue
        hits = [kw for kw in rule.keywords if kw and kw in low]
        if hits:
            scores[rule.name] = len(hits) * rule.score_weight
            matched_map[rule.name] = hits

    if not scores:
        return Classification(category=DEFAULT_CATEGORY, score=0.0)

    best = max(scores, key=lambda name: scores[name])
    return Classification(
        category=best,
        score=scores[best],
        matched_keywords=matched_map.get(best, []),
        scores=scores,
    )
