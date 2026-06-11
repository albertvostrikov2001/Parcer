"""Contact deduplication logic.

Dedup priority: telegram_id -> username -> phone -> username+source.
Works both within a task and across all tasks via the contacts table.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Contact
from app.utils.dates import utcnow


@dataclass
class ContactCandidate:
    telegram_id: int | None = None
    telegram_username: str | None = None
    phone: str | None = None
    author_name: str | None = None
    profile_link: str | None = None
    source_id: int | None = None
    category: str | None = None
    task_id: int | None = None
    message_id: int | None = None


def dedup_key(c: ContactCandidate) -> tuple[str, str] | None:
    """A coarse in-memory key for deduping a single batch before DB lookups."""
    if c.telegram_id:
        return ("id", str(c.telegram_id))
    if c.telegram_username:
        return ("username", c.telegram_username)
    if c.phone:
        return ("phone", c.phone)
    return None


async def find_existing(session: AsyncSession, c: ContactCandidate) -> Contact | None:
    """Find an existing contact matching by id, username or phone (in priority)."""
    conditions = []
    if c.telegram_id:
        conditions.append(Contact.telegram_id == c.telegram_id)
    if c.telegram_username:
        conditions.append(Contact.telegram_username == c.telegram_username)
    if c.phone:
        conditions.append(Contact.phone == c.phone)
    if not conditions:
        return None

    result = await session.execute(select(Contact).where(or_(*conditions)).limit(1))
    return result.scalar_one_or_none()


async def upsert_contact(
    session: AsyncSession, c: ContactCandidate
) -> tuple[Contact, bool]:
    """Insert a new contact or update an existing one.

    Returns ``(contact, is_new)``. On duplicate, fills missing fields and bumps
    ``updated_at`` / ``last_seen_at`` without creating a new row.
    """
    if not (c.telegram_id or c.telegram_username or c.phone):
        # Nothing identifiable; caller should not persist as a contact.
        raise ValueError("contact candidate has no identifying field")

    existing = await find_existing(session, c)
    if existing is not None:
        # Enrich missing data; never overwrite good data with None.
        existing.telegram_id = existing.telegram_id or c.telegram_id
        existing.telegram_username = existing.telegram_username or c.telegram_username
        existing.telegram_profile_link = existing.telegram_profile_link or c.profile_link
        existing.phone = existing.phone or c.phone
        existing.author_name = existing.author_name or c.author_name
        if c.category and c.category != "другое" and not existing.category:
            existing.category = c.category
        existing.last_seen_at = utcnow()
        existing.updated_at = utcnow()
        return existing, False

    contact = Contact(
        telegram_id=c.telegram_id,
        telegram_username=c.telegram_username,
        telegram_profile_link=c.profile_link,
        phone=c.phone,
        author_name=c.author_name,
        source_id=c.source_id,
        first_seen_task_id=c.task_id,
        first_seen_message_id=c.message_id,
        category=c.category,
        last_seen_at=utcnow(),
    )
    session.add(contact)
    await session.flush()
    return contact, True
