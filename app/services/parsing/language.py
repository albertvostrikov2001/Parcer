"""Lightweight Russian-language detection (no ML)."""

from __future__ import annotations

from app.utils.text import cyrillic_ratio

DEFAULT_THRESHOLD = 0.3


def is_russian(text: str | None, threshold: float = DEFAULT_THRESHOLD) -> bool:
    """Return True if the share of Cyrillic letters meets the threshold.

    Short or non-alphabetic texts (just a phone number, for example) are treated
    as passing so we never drop a contact purely for lacking letters.
    """
    if not text:
        return True
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 3:
        return True
    return cyrillic_ratio(text) >= threshold
