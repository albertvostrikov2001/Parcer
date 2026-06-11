"""Source and task-source repository."""

from __future__ import annotations

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Source, SourceStatus, TaskSource
from app.utils.dates import utcnow


async def get_or_create_source(
    session: AsyncSession,
    raw_input: str,
    normalized_ref: str,
    source_type: str,
) -> Source:
    result = await session.execute(
        select(Source).where(Source.normalized_ref == normalized_ref)
    )
    source = result.scalar_one_or_none()
    if source is not None:
        return source
    source = Source(
        raw_input=raw_input,
        normalized_ref=normalized_ref,
        source_type=source_type,
        status=SourceStatus.pending.value,
    )
    session.add(source)
    await session.flush()
    return source


async def link_task_source(session: AsyncSession, task_id: int, source_id: int) -> TaskSource:
    result = await session.execute(
        select(TaskSource).where(
            TaskSource.task_id == task_id, TaskSource.source_id == source_id
        )
    )
    link = result.scalar_one_or_none()
    if link is not None:
        return link
    link = TaskSource(task_id=task_id, source_id=source_id)
    session.add(link)
    await session.flush()
    return link


async def list_sources(session: AsyncSession, limit: int = 100, offset: int = 0) -> list[Source]:
    result = await session.execute(
        select(Source).order_by(desc(Source.updated_at)).limit(limit).offset(offset)
    )
    return list(result.scalars().all())


async def count_sources(session: AsyncSession) -> int:
    result = await session.execute(select(func.count(Source.id)))
    return int(result.scalar_one())


async def update_source_status(
    session: AsyncSession,
    source_id: int,
    *,
    status: str | None = None,
    title: str | None = None,
    username: str | None = None,
    source_type: str | None = None,
    last_message_id: int | None = None,
    last_message_date=None,
) -> None:
    source = await session.get(Source, source_id)
    if source is None:
        return
    if status is not None:
        source.status = status
    if title is not None:
        source.title = title
    if username is not None:
        source.username = username
    if source_type is not None:
        source.source_type = source_type
    if last_message_id is not None:
        source.last_processed_message_id = last_message_id
    if last_message_date is not None:
        source.last_processed_message_date = last_message_date
    source.updated_at = utcnow()
    await session.flush()
