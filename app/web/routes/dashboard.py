"""Dashboard route."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import contacts as contacts_repo
from app.db.repositories import errors as errors_repo
from app.db.repositories import sources as sources_repo
from app.db.repositories import tasks as tasks_repo
from app.db.session import get_session
from app.web.deps import CurrentUser, templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    tasks = await tasks_repo.list_tasks(session, limit=10)
    recent_errors = await errors_repo.recent_errors(session, limit=5)
    context = {
        "request": request,
        "user": user,
        "tasks": tasks,
        "source_count": await sources_repo.count_sources(session),
        "contact_count": await contacts_repo.count_contacts(session),
        "error_count": len(await errors_repo.recent_errors(session, limit=1000)),
        "recent_errors": recent_errors,
        "active": "dashboard",
    }
    return templates.TemplateResponse(request, "dashboard.html", context)
