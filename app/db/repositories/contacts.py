"""Contact and occurrence repository."""

from __future__ import annotations

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Contact, ContactOccurrence


async def add_occurrence(session: AsyncSession, **kwargs) -> ContactOccurrence:
    occ = ContactOccurrence(**kwargs)
    session.add(occ)
    await session.flush()
    return occ


async def contacts_for_task(session: AsyncSession, task_id: int) -> list[Contact]:
    """Contacts first seen in a task OR with an occurrence in that task."""
    occ_subq = select(ContactOccurrence.contact_id).where(
        ContactOccurrence.task_id == task_id
    )
    result = await session.execute(
        select(Contact)
        .where((Contact.first_seen_task_id == task_id) | (Contact.id.in_(occ_subq)))
        .order_by(Contact.id)
    )
    return list(result.scalars().all())


async def occurrence_for_contact_task(
    session: AsyncSession, contact_id: int, task_id: int
) -> ContactOccurrence | None:
    result = await session.execute(
        select(ContactOccurrence)
        .where(
            ContactOccurrence.contact_id == contact_id,
            ContactOccurrence.task_id == task_id,
        )
        .limit(1)
    )
    return result.scalar_one_or_none()


async def recent_contacts(session: AsyncSession, task_id: int, limit: int = 20) -> list[Contact]:
    result = await session.execute(
        select(Contact)
        .where(Contact.first_seen_task_id == task_id)
        .order_by(desc(Contact.created_at))
        .limit(limit)
    )
    return list(result.scalars().all())


async def count_contacts(session: AsyncSession) -> int:
    result = await session.execute(select(func.count(Contact.id)))
    return int(result.scalar_one())
