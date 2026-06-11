"""Resolve normalised source references to Telegram entities.

Only public sources are supported. Private/inaccessible references raise a
``SourceResolutionError`` so the collector can record an error and continue.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.logging import get_logger

logger = get_logger(__name__)


class SourceResolutionError(Exception):
    """Raised when a source cannot be resolved (private, invalid, banned, ...)."""

    def __init__(self, message: str, error_type: str = "resolve_error") -> None:
        super().__init__(message)
        self.error_type = error_type


@dataclass
class ResolvedEntity:
    entity: object
    title: str | None
    username: str | None
    source_type: str  # channel | chat
    # Linked discussion group for a channel's post comments, if any.
    comments_entity: object | None = None
    comments_title: str | None = None


async def resolve_source(client, normalized_ref: str, kind: str) -> ResolvedEntity:
    """Resolve a source ref to an entity, optionally joining public ones.

    ``kind`` is one of: username | invite | private_c.
    """
    # Import Telethon errors lazily so the module imports without Telethon.
    from telethon import functions
    from telethon.errors import (
        ChannelPrivateError,
        FloodWaitError,
        InviteHashExpiredError,
        InviteHashInvalidError,
        UsernameInvalidError,
        UsernameNotOccupiedError,
    )
    from telethon.tl.types import Channel, Chat

    try:
        if kind == "invite":
            code = normalized_ref.lstrip("+")
            # Inspect the invite first; join only public-style invites.
            try:
                await client(functions.messages.ImportChatInviteRequest(code))
            except Exception:  # already a member or cannot join -> try check
                pass
            invite = await client(functions.messages.CheckChatInviteRequest(code))
            entity = getattr(invite, "chat", None) or getattr(invite, "channel", None)
            if entity is None:
                raise SourceResolutionError("invite did not resolve to a chat", "private")
        elif kind == "private_c":
            raise SourceResolutionError(
                "private c/ links are not supported (no public access)", "private"
            )
        else:  # username
            entity = await client.get_entity(normalized_ref)

        title = getattr(entity, "title", None) or getattr(entity, "first_name", None)
        username = getattr(entity, "username", None)
        if isinstance(entity, Channel):
            source_type = "chat" if getattr(entity, "megagroup", False) else "channel"
        elif isinstance(entity, Chat):
            source_type = "chat"
        else:
            raise SourceResolutionError("not a public channel or chat", "invalid")

        # For broadcast channels, fetch the linked discussion group so we can
        # parse post comments (where individual users — and their contacts — are).
        comments_entity = None
        comments_title = None
        if source_type == "channel":
            comments_entity, comments_title = await _get_linked_discussion(client, entity)

        return ResolvedEntity(
            entity, title, username, source_type,
            comments_entity=comments_entity, comments_title=comments_title,
        )

    except FloodWaitError:
        raise  # handled by the collector
    except ChannelPrivateError as exc:
        raise SourceResolutionError("channel is private", "private") from exc
    except (UsernameInvalidError, UsernameNotOccupiedError) as exc:
        raise SourceResolutionError("username invalid or does not exist", "invalid") from exc
    except (InviteHashExpiredError, InviteHashInvalidError) as exc:
        raise SourceResolutionError("invite link expired or invalid", "invalid") from exc
    except SourceResolutionError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise SourceResolutionError(
            f"could not resolve source: {type(exc).__name__}", "unavailable"
        ) from exc


async def _get_linked_discussion(client, channel):
    """Return (entity, title) of a channel's linked discussion group, or (None, None).

    Post comments live in this linked supergroup; that is where commenters'
    usernames/ids (and contacts) can be collected. Failures are non-fatal.
    """
    from telethon import functions

    try:
        full = await client(functions.channels.GetFullChannelRequest(channel))
        linked_id = getattr(full.full_chat, "linked_chat_id", None)
        if not linked_id:
            return None, None
        disc = await client.get_entity(linked_id)
        return disc, getattr(disc, "title", None)
    except Exception as exc:  # noqa: BLE001 - comments are optional
        logger.debug("No linked discussion for channel: %s", type(exc).__name__)
        return None, None


async def maybe_join(client, entity, source_type: str) -> None:
    """Best-effort join of a public channel/chat (allowed for public sources)."""
    from telethon import functions
    from telethon.errors import FloodWaitError

    try:
        await client(functions.channels.JoinChannelRequest(entity))
    except FloodWaitError:
        raise
    except Exception as exc:  # noqa: BLE001 - joining is optional, never fatal
        logger.debug("Join skipped for %s: %s", source_type, type(exc).__name__)
