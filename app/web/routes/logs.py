"""Errors / logs route."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import errors as errors_repo
from app.db.session import get_session
from app.services.logs.reader import read_log_tail
from app.web.deps import CurrentUser, templates

router = APIRouter()


@router.get("/logs", response_class=HTMLResponse)
async def logs_page(
    request: Request,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    errors = await errors_repo.recent_errors(session, limit=100)
    log_lines = read_log_tail(200)
    return templates.TemplateResponse(
        request,
        "logs.html",
        {
            "user": user, "errors": errors,
            "log_lines": log_lines, "active": "logs",
        },
    )
