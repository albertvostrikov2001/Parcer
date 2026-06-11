"""Validation helpers for Telegram usernames and references."""

from __future__ import annotations

import re

# Telegram usernames: 5-32 chars, letters/digits/underscore, must start with a letter.
USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{4,31}$")

# Invite links and private c/ links use different rules.
INVITE_RE = re.compile(r"^[A-Za-z0-9_-]{10,}$")


def is_valid_username(username: str | None) -> bool:
    if not username:
        return False
    return bool(USERNAME_RE.match(username))


def is_valid_invite(code: str | None) -> bool:
    if not code:
        return False
    return bool(INVITE_RE.match(code))
