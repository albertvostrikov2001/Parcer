"""Message repository."""

from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Message


async def add_message(session: AsyncSession, **kwargs) -> Message:
    msg = Message(**kwargs)
    session.add(msg)
    await session.flush()
    return msg


async def relevant_without_contacts(session: AsyncSession, task_id: int) -> list[Message]:
    """Relevant messages stored separately (not part of the Contacts sheet)."""
    result = await session.execute(
        select(Message)
        .where(Message.task_id == task_id, Message.is_relevant.is_(True))
        .order_by(desc(Message.message_date))
    )
    return list(result.scalars().all())
