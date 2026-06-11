"""Stream messages from a resolved Telegram entity.

Yields :class:`RawMessage` objects one at a time so the runner can process and
persist incrementally without loading an entire channel into memory.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime

from app.core.logging import get_logger
from app.services.parsing.message_processor import RawMessage
from app.utils.dates import ensure_aware

logger = get_logger(__name__)


# Per-message sleep (seconds) and batch size by speed mode.
SPEED_PROFILES = {
    "cautious": {"per_source_delay": 5.0, "request_batch": 50, "min_request_interval": 1.0},
    "normal": {"per_source_delay": 2.0, "request_batch": 100, "min_request_interval": 0.4},
    "fast": {"per_source_delay": 0.5, "request_batch": 200, "min_request_interval": 0.1},
}


def speed_profile(speed_mode: str) -> dict:
    return SPEED_PROFILES.get(speed_mode, SPEED_PROFILES["cautious"])


def _build_message_link(username: str | None, entity_id: int | None, msg_id: int) -> str | None:
    if username:
        return f"https://t.me/{username}/{msg_id}"
    if entity_id:
        # Public-style c/ link for supergroups/channels.
        short_id = str(entity_id).removeprefix("-100")
        return f"https://t.me/c/{short_id}/{msg_id}"
    return None


async def iter_messages(
    client,
    entity,
    *,
    username: str | None,
    min_date: datetime | None,
    max_date: datetime | None,
    offset_id: int = 0,
) -> AsyncIterator[RawMessage]:
    """Iterate messages newest-to-oldest, stopping at ``min_date``.

    ``offset_id`` lets a resumed task continue from older messages: iteration
    begins just below the last processed message id.
    """
    entity_id = getattr(entity, "id", None)
    min_date = ensure_aware(min_date)
    max_date = ensure_aware(max_date)

    async for message in client.iter_messages(entity, offset_id=offset_id or 0):
        msg_date = ensure_aware(getattr(message, "date", None))

        # Stop once we go past the lower date bound (messages are newest-first).
        if min_date and msg_date and msg_date < min_date:
            break
        if max_date and msg_date and msg_date > max_date:
            continue

        sender = None
        try:
            sender = await message.get_sender()
        except Exception:  # noqa: BLE001 - sender may be unavailable
            sender = None

        author_username = getattr(sender, "username", None)
        author_name = None
        if sender is not None:
            first = getattr(sender, "first_name", None) or ""
            last = getattr(sender, "last_name", None) or ""
            author_name = (first + " " + last).strip() or getattr(sender, "title", None)

        yield RawMessage(
            telegram_message_id=message.id,
            text=message.message or "",
            date=msg_date,
            author_id=getattr(sender, "id", None) or getattr(message, "sender_id", None),
            author_username=author_username,
            author_name=author_name,
            message_link=_build_message_link(username, entity_id, message.id),
        )
