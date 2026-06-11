"""Combine filtering, extraction and classification for a single message."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.services.parsing.classifier import CategoryRule, classify
from app.services.parsing.contact_extractor import extract_contacts
from app.services.parsing.filters import (
    FilterConfig,
    evaluate_text_filters,
    passes_date,
)
from app.services.parsing.normalizer import (
    normalize_author_name,
    normalize_username,
    profile_link,
)
from app.utils.text import truncate


@dataclass
class RawMessage:
    """Normalised view of a Telegram message handed to the processor."""

    telegram_message_id: int
    text: str | None
    date: datetime | None
    author_id: int | None = None
    author_username: str | None = None
    author_name: str | None = None
    message_link: str | None = None


@dataclass
class ProcessedContact:
    telegram_id: int | None = None
    telegram_username: str | None = None
    phone: str | None = None
    profile_link: str | None = None
    author_name: str | None = None


@dataclass
class ProcessedMessage:
    raw: RawMessage
    is_relevant: bool
    skip_reason: str | None = None
    matched_keywords: list[str] = field(default_factory=list)
    matched_negative: list[str] = field(default_factory=list)
    category: str | None = None
    contacts: list[ProcessedContact] = field(default_factory=list)

    @property
    def has_contacts(self) -> bool:
        return bool(self.contacts)


def process_message(
    msg: RawMessage,
    filter_cfg: FilterConfig,
    rules: list[CategoryRule],
) -> ProcessedMessage:
    """Run the full per-message pipeline.

    Order: date -> negative words -> keywords -> language -> classify -> extract.
    Author username is always captured as a contact even when the text has none.
    """
    # Date filter first (cheap, metadata only).
    if not passes_date(msg.date, filter_cfg):
        return ProcessedMessage(raw=msg, is_relevant=False, skip_reason="out_of_date_range")

    text_result = evaluate_text_filters(msg.text, filter_cfg)
    if not text_result.passed:
        return ProcessedMessage(
            raw=msg,
            is_relevant=False,
            skip_reason=text_result.reason,
            matched_negative=text_result.matched_negative,
        )

    classification = classify(msg.text, rules)
    extracted = extract_contacts(msg.text)

    contacts: list[ProcessedContact] = []

    # 1. Author username (kept even without phone/username in text).
    author_username = normalize_username(msg.author_username)
    if author_username or msg.author_id:
        contacts.append(
            ProcessedContact(
                telegram_id=msg.author_id,
                telegram_username=author_username,
                profile_link=profile_link(author_username),
                author_name=normalize_author_name(msg.author_name),
            )
        )

    # 2. Phones found in text -> attach to author identity when available.
    for phone in extracted.phones:
        contacts.append(
            ProcessedContact(
                telegram_id=msg.author_id,
                telegram_username=author_username,
                phone=phone,
                profile_link=profile_link(author_username),
                author_name=normalize_author_name(msg.author_name),
            )
        )

    # 3. Usernames mentioned in text (potential leads other than the author).
    for uname in extracted.usernames:
        if uname == author_username:
            continue
        contacts.append(
            ProcessedContact(
                telegram_username=uname,
                profile_link=profile_link(uname),
            )
        )

    # Apply phone/username requirement filters at the message level.
    if filter_cfg.require_phone and not extracted.phones:
        return ProcessedMessage(
            raw=msg,
            is_relevant=False,
            skip_reason="no_phone",
            matched_keywords=text_result.matched_keywords,
        )
    if filter_cfg.require_username and not (author_username or extracted.usernames):
        return ProcessedMessage(
            raw=msg,
            is_relevant=False,
            skip_reason="no_username",
            matched_keywords=text_result.matched_keywords,
        )

    # Drop contacts with no identifying field.
    contacts = [c for c in contacts if c.telegram_id or c.telegram_username or c.phone]

    return ProcessedMessage(
        raw=msg,
        is_relevant=True,
        matched_keywords=text_result.matched_keywords,
        matched_negative=text_result.matched_negative,
        category=classification.category,
        contacts=contacts,
    )


def context_snippet(text: str | None) -> str:
    return truncate(text, 300)
