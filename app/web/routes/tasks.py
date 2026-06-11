"""Task routes: create, detail, control actions, export."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models import TaskStatus
from app.db.repositories import categories as categories_repo
from app.db.repositories import contacts as contacts_repo
from app.db.repositories import errors as errors_repo
from app.db.repositories import exports as exports_repo
from app.db.repositories import messages as messages_repo
from app.db.repositories import sources as sources_repo
from app.db.repositories import tasks as tasks_repo
from app.db.session import SessionLocal, get_session
from app.schemas.tasks import TaskCreateData
from app.services.export.csv_exporter import build_csv
from app.services.export.excel_exporter import build_workbook
from app.services.parsing.source_parser import parse_sources
from app.services.tasks import queue
from app.utils.dates import ensure_aware
from app.utils.files import read_csv_first_column, read_text_lines
from app.utils.text import parse_keyword_blob
from app.web.deps import CurrentUser, templates

logger = get_logger(__name__)
router = APIRouter()


@router.get("/tasks/new", response_class=HTMLResponse)
async def new_task_form(
    request: Request,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    cats = await categories_repo.list_categories(session)
    return templates.TemplateResponse(
        request,
        "task_new.html",
        {"user": user, "categories": cats, "active": "new", "error": None},
    )


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            return ensure_aware(datetime.strptime(value, fmt))
        except ValueError:
            continue
    return None


@router.post("/tasks/new")
async def create_task(
    request: Request,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
    title: str = Form("Parsing task"),
    sources_text: str = Form(""),
    keywords_text: str = Form(""),
    negative_text: str = Form(""),
    period_days: str = Form(""),
    date_from: str = Form(""),
    date_to: str = Form(""),
    speed_mode: str = Form("cautious"),
    categories: list[str] = Form(default=[]),
    require_russian: bool = Form(False),
    require_phone: bool = Form(False),
    require_username: bool = Form(False),
    parse_comments: bool = Form(False),
    source_types: list[str] = Form(default=[]),
    sources_file: UploadFile | None = File(None),
    keywords_file: UploadFile | None = File(None),
):
    # --- Collect source lines from textarea + uploaded files ---
    lines: list[str] = read_text_lines(sources_text) if sources_text else []
    if sources_file is not None and sources_file.filename:
        content = await sources_file.read()
        if sources_file.filename.lower().endswith(".csv"):
            lines += read_csv_first_column(content)
        else:
            lines += read_text_lines(content)

    valid, invalid = parse_sources(lines)
    if not valid:
        cats = await categories_repo.list_categories(session)
        return templates.TemplateResponse(
            request,
            "task_new.html",
            {
                "user": user, "categories": cats, "active": "new",
                "error": "Не найдено ни одного корректного источника.",
            },
            status_code=400,
        )

    # --- Keywords ---
    keyword_list = parse_keyword_blob(keywords_text)
    if keywords_file is not None and keywords_file.filename:
        kw_content = await keywords_file.read()
        keyword_list += parse_keyword_blob("\n".join(read_text_lines(kw_content)))
    keyword_list = list(dict.fromkeys(keyword_list))
    negative_list = parse_keyword_blob(negative_text)

    data = TaskCreateData(
        title=title.strip() or "Parsing task",
        keywords=keyword_list,
        negative_keywords=negative_list,
        categories=categories,
        period_days=int(period_days) if period_days.strip().isdigit() else None,
        date_from=_parse_dt(date_from),
        date_to=_parse_dt(date_to),
        speed_mode=speed_mode if speed_mode in {"cautious", "normal", "fast"} else "cautious",
        require_russian=require_russian,
        require_phone=require_phone,
        require_username=require_username,
        parse_comments=parse_comments,
        source_types=source_types,
    )

    # --- Persist task + sources ---
    task = await tasks_repo.create_task(
        session,
        title=data.title,
        status=TaskStatus.created.value,
        period_days=data.period_days,
        date_from=data.date_from,
        date_to=data.date_to,
        speed_mode=data.speed_mode,
        filters=data.filters_dict(),
        keywords=data.keywords,
        negative_keywords=data.negative_keywords,
        categories=data.categories,
        stats={},
    )
    for parsed in valid:
        src = await sources_repo.get_or_create_source(
            session, parsed.raw_input, parsed.normalized_ref, parsed.source_type
        )
        await sources_repo.link_task_source(session, task.id, src.id)
    await session.commit()

    if invalid:
        logger.info("Task %s: skipped %d invalid source lines", task.id, len(invalid))

    await queue.enqueue_task(task.id)
    return RedirectResponse(url=f"/tasks/{task.id}", status_code=303)


@router.get("/tasks/{task_id}", response_class=HTMLResponse)
async def task_detail(
    task_id: int,
    request: Request,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    task = await tasks_repo.get_task(session, task_id)
    if task is None:
        return RedirectResponse(url="/", status_code=303)
    task_sources = await tasks_repo.get_task_sources(session, task_id)
    sources_map = {}
    for ts in task_sources:
        from app.db.models import Source

        sources_map[ts.id] = await session.get(Source, ts.source_id)
    context = {
        "request": request,
        "user": user,
        "task": task,
        "task_sources": task_sources,
        "sources_map": sources_map,
        "recent_contacts": await contacts_repo.recent_contacts(session, task_id, 20),
        "recent_errors": await errors_repo.errors_for_task(session, task_id),
        "exports": [e for e in await exports_repo.list_exports(session, 200) if e.task_id == task_id],
        "active": "tasks",
    }
    return templates.TemplateResponse(request, "task_detail.html", context)


@router.get("/tasks/{task_id}/progress", response_class=HTMLResponse)
async def task_progress(
    task_id: int,
    request: Request,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    """HTMX partial: live progress block, polled from the detail page."""
    task = await tasks_repo.get_task(session, task_id)
    if task is None:
        return HTMLResponse("", status_code=404)
    return templates.TemplateResponse(
        request,
        "partials/task_progress.html",
        {"task": task},
    )


# --- Control actions ---
@router.post("/tasks/{task_id}/pause")
async def pause(task_id: int, user: str = CurrentUser):
    await queue.pause_task(task_id)
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


@router.post("/tasks/{task_id}/resume")
async def resume(task_id: int, user: str = CurrentUser):
    await queue.resume_task(task_id)
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


@router.post("/tasks/{task_id}/cancel")
async def cancel(task_id: int, user: str = CurrentUser):
    await queue.cancel_task(task_id)
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


@router.post("/tasks/{task_id}/retry")
async def retry(task_id: int, user: str = CurrentUser):
    await queue.retry_task(task_id)
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


# --- Exports ---
@router.post("/tasks/{task_id}/export/{fmt}")
async def export(task_id: int, fmt: str, user: str = CurrentUser):
    async with SessionLocal() as session:
        if fmt == "csv":
            path = await build_csv(session, task_id)
            export_type = "csv"
        else:
            path = await build_workbook(session, task_id)
            export_type = "xlsx"
        size = path.stat().st_size
        await exports_repo.add_export(
            session, task_id=task_id, export_type=export_type,
            file_path=str(path), file_size=size,
        )
        await session.commit()
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


@router.get("/tasks/{task_id}/relevant", response_class=HTMLResponse)
async def relevant_messages(
    task_id: int,
    request: Request,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    msgs = await messages_repo.relevant_without_contacts(session, task_id)
    return templates.TemplateResponse(
        request,
        "partials/relevant_messages.html",
        {"messages": msgs[:100], "task_id": task_id},
    )
