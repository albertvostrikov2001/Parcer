"""Category management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import categories as categories_repo
from app.db.session import get_session
from app.utils.text import parse_keyword_blob
from app.web.deps import CurrentUser, templates

router = APIRouter()


@router.get("/categories", response_class=HTMLResponse)
async def categories_page(
    request: Request,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    cats = await categories_repo.list_categories(session)
    return templates.TemplateResponse(
        request,
        "categories.html",
        {"user": user, "categories": cats, "active": "categories"},
    )


@router.post("/categories/{category_id}")
async def update_category(
    category_id: int,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
    keywords: str = Form(""),
    score_weight: float = Form(1.0),
    enabled: bool = Form(False),
):
    await categories_repo.update_category(
        session,
        category_id,
        keywords=parse_keyword_blob(keywords),
        score_weight=score_weight,
        enabled=enabled,
    )
    await session.commit()
    return RedirectResponse(url="/categories", status_code=303)
