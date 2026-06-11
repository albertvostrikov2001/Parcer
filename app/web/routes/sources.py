"""Sources listing route."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import sources as sources_repo
from app.db.session import get_session
from app.web.deps import CurrentUser, templates

router = APIRouter()


@router.get("/sources", response_class=HTMLResponse)
async def sources_page(
    request: Request,
    page: int = 1,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    page = max(page, 1)
    per_page = 50
    items = await sources_repo.list_sources(session, limit=per_page, offset=(page - 1) * per_page)
    total = await sources_repo.count_sources(session)
    return templates.TemplateResponse(
        request,
        "sources.html",
        {
            "user": user, "sources": items,
            "page": page, "per_page": per_page, "total": total,
            "has_next": page * per_page < total, "active": "sources",
        },
    )
