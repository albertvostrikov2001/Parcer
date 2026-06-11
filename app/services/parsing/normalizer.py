"""Normalisation of phone numbers and Telegram usernames."""

from __future__ import annotations

import re

from app.utils.validators import is_valid_username

_DIGITS_RE = re.compile(r"\d")
# Obvious junk: too many repeated digits in a row, e.g. 0000000000.
_REPEAT_RE = re.compile(r"(\d)\1{7,}")


def normalize_phone(raw: str | None) -> str | None:
    """Normalise a phone number to ``+7XXXXXXXXXX`` for Russian numbers.

    Returns ``None`` for values that cannot be a plausible RU/CIS mobile/landline.
    Non-Russian international numbers are kept in ``+<digits>`` form if length is sane.
    """
    if not raw:
        return None

    has_plus = raw.strip().startswith("+")
    digits = "".join(_DIGITS_RE.findall(raw))
    if not digits:
        return None

    # Reject junk like long repeated sequences.
    if _REPEAT_RE.search(digits):
        return None

    # Russian / Kazakhstan 11-digit numbers starting with 7 or 8.
    if len(digits) == 11 and digits[0] in {"7", "8"}:
        return "+7" + digits[1:]

    # 10-digit national number (no country code) -> assume RU.
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits

    # Generic international number with explicit +.
    if has_plus and 10 <= len(digits) <= 15:
        return "+" + digits

    return None


def normalize_username(raw: str | None) -> str | None:
    """Normalise a Telegram username: strip @, lowercase, validate."""
    if not raw:
        return None
    candidate = raw.strip()
    if candidate.lower().startswith("https://t.me/"):
        candidate = candidate[len("https://t.me/") :]
    elif candidate.lower().startswith("t.me/"):
        candidate = candidate[len("t.me/") :]
    candidate = candidate.lstrip("@").strip("/")
    candidate = candidate.split("?")[0].split("/")[0]
    candidate = candidate.lower()
    if is_valid_username(candidate):
        return candidate
    return None


def profile_link(username: str | None) -> str | None:
    username = normalize_username(username)
    if not username:
        return None
    return f"https://t.me/{username}"


def normalize_author_name(raw: str | None) -> str | None:
    """Clean an author display name without guessing identity."""
    if not raw:
        return None
    cleaned = re.sub(r"\s+", " ", raw).strip()
    return cleaned or None
