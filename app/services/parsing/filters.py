"""Message filtering: keywords, negative keywords, language, date, source type."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.services.parsing.language import is_russian
from app.utils.dates import ensure_aware
from app.utils.text import to_lower


@dataclass
class FilterConfig:
    keywords: list[str] = field(default_factory=list)
    negative_keywords: list[str] = field(default_factory=list)
    require_russian: bool = False
    russian_threshold: float = 0.3
    require_phone: bool = False
    require_username: bool = False
    date_from: datetime | None = None
    date_to: datetime | None = None
    source_types: list[str] = field(default_factory=list)
    # For channels: parse the linked discussion group (post comments).
    parse_comments: bool = True


@dataclass
class FilterResult:
    passed: bool
    reason: str | None = None
    matched_keywords: list[str] = field(default_factory=list)
    matched_negative: list[str] = field(default_factory=list)


def _contains(haystack: str, needle: str) -> bool:
    return needle in haystack


def find_negative(text: str, negatives: list[str]) -> list[str]:
    low = to_lower(text)
    return [kw for kw in negatives if kw and _contains(low, kw)]


def find_keywords(text: str, keywords: list[str]) -> list[str]:
    low = to_lower(text)
    return [kw for kw in keywords if kw and _contains(low, kw)]


def passes_date(message_date: datetime | None, cfg: FilterConfig) -> bool:
    if message_date is None:
        return True
    msg = ensure_aware(message_date)
    if cfg.date_from and msg < ensure_aware(cfg.date_from):
        return False
    if cfg.date_to and msg > ensure_aware(cfg.date_to):
        return False
    return True


def evaluate_text_filters(text: str | None, cfg: FilterConfig) -> FilterResult:
    """Apply negative words first, then keywords, then language.

    Date / phone / username filters are applied separately by the processor since
    they require message metadata or extraction results.
    """
    text = text or ""

    # 1. Negative keywords applied BEFORE anything else.
    negatives = find_negative(text, cfg.negative_keywords)
    if negatives:
        return FilterResult(False, reason="negative_keyword", matched_negative=negatives)

    # 2. Keywords: if any configured, at least one must match.
    matched: list[str] = []
    if cfg.keywords:
        matched = find_keywords(text, cfg.keywords)
        if not matched:
            return FilterResult(False, reason="no_keyword_match")

    # 3. Russian language filter.
    if cfg.require_russian and not is_russian(text, cfg.russian_threshold):
        return FilterResult(False, reason="not_russian", matched_keywords=matched)

    return FilterResult(True, matched_keywords=matched)
