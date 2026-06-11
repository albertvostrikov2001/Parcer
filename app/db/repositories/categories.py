"""Category repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Category
from app.services.parsing.classifier import CategoryRule


async def list_categories(session: AsyncSession) -> list[Category]:
    result = await session.execute(select(Category).order_by(Category.id))
    return list(result.scalars().all())


async def enabled_rules(session: AsyncSession) -> list[CategoryRule]:
    cats = await list_categories(session)
    return [
        CategoryRule(
            name=c.name,
            keywords=list(c.keywords or []),
            score_weight=c.score_weight,
            enabled=c.enabled,
        )
        for c in cats
        if c.enabled
    ]


async def get_category(session: AsyncSession, category_id: int) -> Category | None:
    return await session.get(Category, category_id)


async def update_category(
    session: AsyncSession,
    category_id: int,
    *,
    keywords: list[str] | None = None,
    score_weight: float | None = None,
    enabled: bool | None = None,
) -> Category | None:
    cat = await session.get(Category, category_id)
    if cat is None:
        return None
    if keywords is not None:
        cat.keywords = keywords
    if score_weight is not None:
        cat.score_weight = score_weight
    if enabled is not None:
        cat.enabled = enabled
    await session.flush()
    return cat
