"""Error log repository."""

from __future__ import annotations

import traceback as tb_module

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ErrorLog


async def log_error(
    session: AsyncSession,
    *,
    error_type: str,
    error_message: str,
    task_id: int | None = None,
    source_id: int | None = None,
    exc: BaseException | None = None,
) -> ErrorLog:
    short_tb = None
    if exc is not None:
        lines = tb_module.format_exception(type(exc), exc, exc.__traceback__)
        short_tb = "".join(lines)[-2000:]
    error = ErrorLog(
        task_id=task_id,
        source_id=source_id,
        error_type=error_type[:80],
        error_message=str(error_message)[:2000],
        traceback_short=short_tb,
    )
    session.add(error)
    await session.flush()
    return error


async def recent_errors(
    session: AsyncSession, task_id: int | None = None, limit: int = 100
) -> list[ErrorLog]:
    stmt = select(ErrorLog).order_by(desc(ErrorLog.created_at)).limit(limit)
    if task_id is not None:
        stmt = stmt.where(ErrorLog.task_id == task_id)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def errors_for_task(session: AsyncSession, task_id: int) -> list[ErrorLog]:
    result = await session.execute(
        select(ErrorLog).where(ErrorLog.task_id == task_id).order_by(ErrorLog.created_at)
    )
    return list(result.scalars().all())
