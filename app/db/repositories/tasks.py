"""Task repository."""

from __future__ import annotations

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Task, TaskSource, TaskStatus
from app.utils.dates import utcnow


async def create_task(session: AsyncSession, **kwargs) -> Task:
    task = Task(**kwargs)
    session.add(task)
    await session.flush()
    return task


async def get_task(session: AsyncSession, task_id: int) -> Task | None:
    return await session.get(Task, task_id)


async def list_tasks(session: AsyncSession, limit: int = 50, offset: int = 0) -> list[Task]:
    result = await session.execute(
        select(Task).order_by(desc(Task.created_at)).limit(limit).offset(offset)
    )
    return list(result.scalars().all())


async def count_tasks(session: AsyncSession) -> int:
    result = await session.execute(select(func.count(Task.id)))
    return int(result.scalar_one())


async def set_status(session: AsyncSession, task_id: int, status: str) -> None:
    task = await session.get(Task, task_id)
    if task is None:
        return
    task.status = status
    now = utcnow()
    if status == TaskStatus.running.value and task.started_at is None:
        task.started_at = now
    if status == TaskStatus.paused.value:
        task.paused_at = now
    if status in {TaskStatus.completed.value, TaskStatus.failed.value, TaskStatus.cancelled.value}:
        task.completed_at = now
    await session.flush()


async def update_stats(session: AsyncSession, task_id: int, stats: dict) -> None:
    task = await session.get(Task, task_id)
    if task is not None:
        task.stats = stats
        await session.flush()


async def next_queued_task(session: AsyncSession) -> Task | None:
    result = await session.execute(
        select(Task)
        .where(Task.status == TaskStatus.queued.value)
        .order_by(Task.created_at)
        .limit(1)
    )
    return result.scalar_one_or_none()


async def get_task_sources(session: AsyncSession, task_id: int) -> list[TaskSource]:
    result = await session.execute(
        select(TaskSource).where(TaskSource.task_id == task_id).order_by(TaskSource.id)
    )
    return list(result.scalars().all())


async def reset_running_to_paused(session: AsyncSession) -> int:
    """On startup, mark interrupted running tasks as paused for safe resume."""
    result = await session.execute(
        select(Task).where(Task.status == TaskStatus.running.value)
    )
    tasks = list(result.scalars().all())
    for task in tasks:
        task.status = TaskStatus.paused.value
        task.paused_at = utcnow()
    await session.flush()
    return len(tasks)
