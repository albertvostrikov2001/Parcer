"""Export history repository."""

from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Export


async def add_export(
    session: AsyncSession, *, task_id: int, export_type: str, file_path: str, file_size: int
) -> Export:
    export = Export(
        task_id=task_id,
        export_type=export_type,
        file_path=file_path,
        file_size=file_size,
    )
    session.add(export)
    await session.flush()
    return export


async def list_exports(session: AsyncSession, limit: int = 100) -> list[Export]:
    result = await session.execute(
        select(Export).order_by(desc(Export.created_at)).limit(limit)
    )
    return list(result.scalars().all())


async def get_export(session: AsyncSession, export_id: int) -> Export | None:
    return await session.get(Export, export_id)
