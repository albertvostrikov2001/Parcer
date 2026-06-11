"""Text helpers shared by filters, classifier and extractor."""

from __future__ import annotations

import re

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_whitespace(text: str | None) -> str:
    if not text:
        return ""
    return _WHITESPACE_RE.sub(" ", text).strip()


def to_lower(text: str | None) -> str:
    return (text or "").lower()


def cyrillic_ratio(text: str | None) -> float:
    """Fraction of alphabetic characters that are Cyrillic (0.0–1.0)."""
    if not text:
        return 0.0
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    cyrillic = sum(1 for c in letters if "Ѐ" <= c <= "ӿ")
    return cyrillic / len(letters)


def truncate(text: str | None, limit: int = 300) -> str:
    text = normalize_whitespace(text)
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def parse_keyword_blob(blob: str | None) -> list[str]:
    """Parse keywords separated by commas and/or new lines into a clean list."""
    if not blob:
        return []
    raw = re.split(r"[,\n\r]+", blob)
    seen: set[str] = set()
    result: list[str] = []
    for item in raw:
        kw = normalize_whitespace(item).lower()
        if kw and kw not in seen:
            seen.add(kw)
            result.append(kw)
    return result
