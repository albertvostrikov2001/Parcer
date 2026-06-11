"""Extract phones and usernames from free-form message text."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.services.parsing.normalizer import normalize_phone, normalize_username

# Phone candidates: optional +, country code, separators. Captures RU formats like
# +7 (999) 123-45-67, 8-999-123-45-67, 89991234567, +79991234567.
_PHONE_RE = re.compile(
    r"(?<!\w)(\+?\d[\d\s\-()]{8,16}\d)(?!\w)"
)

# Username candidates: @name or t.me/name links inside text.
_USERNAME_RE = re.compile(
    r"(?:@|(?:https?://)?t\.me/)([A-Za-z][A-Za-z0-9_]{4,31})\b",
    re.IGNORECASE,
)


@dataclass
class ExtractedContacts:
    phones: list[str] = field(default_factory=list)
    usernames: list[str] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not self.phones and not self.usernames


def extract_phones(text: str | None) -> list[str]:
    if not text:
        return []
    found: list[str] = []
    for match in _PHONE_RE.finditer(text):
        normalized = normalize_phone(match.group(1))
        if normalized and normalized not in found:
            found.append(normalized)
    return found


def extract_usernames(text: str | None) -> list[str]:
    if not text:
        return []
    found: list[str] = []
    for match in _USERNAME_RE.finditer(text):
        normalized = normalize_username(match.group(1))
        # Skip common non-personal handles that are clearly links to channels?
        if normalized and normalized not in found:
            found.append(normalized)
    return found


def extract_contacts(text: str | None) -> ExtractedContacts:
    return ExtractedContacts(
        phones=extract_phones(text),
        usernames=extract_usernames(text),
    )
