"""Parse and normalise Telegram source references.

Supported inputs:
    https://t.me/name      t.me/name      @name
    https://t.me/+invite   https://t.me/joinchat/invite
    https://t.me/c/123456  (private numeric)
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.utils.validators import is_valid_invite, is_valid_username


@dataclass
class ParsedSource:
    raw_input: str
    normalized_ref: str | None
    source_type: str  # "channel" | "chat" | "unknown"
    kind: str  # "username" | "invite" | "private_c"
    valid: bool
    error: str | None = None


_TME_PREFIX_RE = re.compile(r"^(?:https?://)?(?:www\.)?t\.me/", re.IGNORECASE)


def parse_source(raw: str) -> ParsedSource:
    original = raw
    text = (raw or "").strip()
    if not text:
        return ParsedSource(original, None, "unknown", "username", False, "empty line")

    # Strip surrounding angle brackets / quotes that sneak in from copy-paste.
    text = text.strip("<>\"' ")

    # @name form.
    if text.startswith("@"):
        username = text[1:].split("?")[0].strip("/").lower()
        if is_valid_username(username):
            return ParsedSource(original, username, "unknown", "username", True)
        return ParsedSource(original, None, "unknown", "username", False, "invalid username")

    # t.me / https://t.me forms.
    if _TME_PREFIX_RE.match(text):
        rest = _TME_PREFIX_RE.sub("", text).strip("/")
        rest = rest.split("?")[0]

        # Invite link: +HASH or joinchat/HASH
        if rest.startswith("+"):
            code = rest[1:]
            if is_valid_invite(code):
                return ParsedSource(original, f"+{code}", "chat", "invite", True)
            return ParsedSource(original, None, "chat", "invite", False, "invalid invite")
        if rest.lower().startswith("joinchat/"):
            code = rest.split("/", 1)[1]
            if is_valid_invite(code):
                return ParsedSource(original, f"+{code}", "chat", "invite", True)
            return ParsedSource(original, None, "chat", "invite", False, "invalid invite")

        # Private numeric link t.me/c/123456[/456]
        if rest.lower().startswith("c/"):
            parts = rest.split("/")
            if len(parts) >= 2 and parts[1].isdigit():
                return ParsedSource(original, f"c/{parts[1]}", "unknown", "private_c", True)
            return ParsedSource(original, None, "unknown", "private_c", False, "invalid c/ link")

        # Plain username link.
        username = rest.split("/")[0].lower()
        if is_valid_username(username):
            return ParsedSource(original, username, "unknown", "username", True)
        return ParsedSource(original, None, "unknown", "username", False, "invalid username")

    # Bare username without @ or t.me.
    username = text.split("?")[0].strip("/").lower()
    if is_valid_username(username):
        return ParsedSource(original, username, "unknown", "username", True)

    return ParsedSource(original, None, "unknown", "username", False, "unrecognised format")


def parse_sources(lines: list[str]) -> tuple[list[ParsedSource], list[ParsedSource]]:
    """Parse many lines, dedupe by normalized_ref.

    Returns ``(valid_unique, invalid)``.
    """
    valid: list[ParsedSource] = []
    invalid: list[ParsedSource] = []
    seen: set[str] = set()

    for line in lines:
        parsed = parse_source(line)
        if not parsed.valid or not parsed.normalized_ref:
            invalid.append(parsed)
            continue
        if parsed.normalized_ref in seen:
            continue
        seen.add(parsed.normalized_ref)
        valid.append(parsed)

    return valid, invalid
