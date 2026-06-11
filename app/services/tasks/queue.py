"""Thin helper around the DB-backed queue.

The queue itself lives in the ``tasks`` table (status = ``queued``). This module
exposes a small convenience API so routes don't import the manager internals
directly, keeping a seam for swapping in Celery/RQ later.
"""

from __future__ import annotations

from app.services.tasks.manager import get_task_manager


async def enqueue_task(task_id: int) -> None:
    await get_task_manager().enqueue(task_id)


async def pause_task(task_id: int) -> bool:
    return await get_task_manager().pause(task_id)


async def resume_task(task_id: int) -> bool:
    return await get_task_manager().resume(task_id)


async def cancel_task(task_id: int) -> bool:
    return await get_task_manager().cancel(task_id)


async def retry_task(task_id: int) -> bool:
    return await get_task_manager().retry(task_id)
