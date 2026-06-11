"""Build a formatted .xlsx workbook for a task.

Sheets: Contacts, Sources Stats, Run Summary, Errors, Settings.
Formatting: frozen header row, auto column width, autofilter, date formatting,
status colours, wrapped context text, distinct header styling.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.paths import EXPORT_DIR, ensure_data_dirs
from app.db.models import Source, Task
from app.db.repositories import categories as categories_repo
from app.db.repositories import contacts as contacts_repo
from app.db.repositories import errors as errors_repo
from app.db.repositories import tasks as tasks_repo
from app.utils.dates import format_dt

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")
STATUS_COLOURS = {
    "ok": "C6EFCE",
    "completed": "C6EFCE",
    "error": "FFC7CE",
    "failed": "FFC7CE",
    "private": "FFEB9C",
    "unavailable": "FFEB9C",
    "invalid": "FFEB9C",
    "cancelled": "D9D9D9",
    "paused": "FFEB9C",
}


def _style_header(ws: Worksheet, ncols: int) -> None:
    for col in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}1"


def _autosize(ws: Worksheet, wrap_columns: set[int] | None = None, max_width: int = 60) -> None:
    wrap_columns = wrap_columns or set()
    for col_cells in ws.columns:
        col_idx = col_cells[0].column
        letter = get_column_letter(col_idx)
        length = 0
        for cell in col_cells:
            value = "" if cell.value is None else str(cell.value)
            longest_line = max((len(line) for line in value.splitlines()), default=0)
            length = max(length, longest_line)
        ws.column_dimensions[letter].width = min(max(length + 2, 10), max_width)
        if col_idx in wrap_columns:
            for cell in col_cells[1:]:
                cell.alignment = Alignment(wrap_text=True, vertical="top")


def _write_rows(ws: Worksheet, headers: list[str], rows: list[list]) -> None:
    ws.append(headers)
    for row in rows:
        ws.append(row)
    _style_header(ws, len(headers))


def _colour_status_column(ws: Worksheet, status_col: int) -> None:
    for row in range(2, ws.max_row + 1):
        cell = ws.cell(row=row, column=status_col)
        colour = STATUS_COLOURS.get(str(cell.value).lower()) if cell.value else None
        if colour:
            cell.fill = PatternFill("solid", fgColor=colour)


async def build_workbook(session: AsyncSession, task_id: int) -> Path:
    ensure_data_dirs()
    task = await tasks_repo.get_task(session, task_id)
    if task is None:
        raise ValueError(f"Task {task_id} not found")

    wb = Workbook()

    await _sheet_contacts(wb, session, task)
    await _sheet_sources(wb, session, task)
    _sheet_summary(wb, task)
    await _sheet_errors(wb, session, task)
    await _sheet_settings(wb, session, task)

    # Remove default empty sheet if still present.
    if "Sheet" in wb.sheetnames:
        del wb["Sheet"]

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = EXPORT_DIR / f"task_{task_id}_{timestamp}.xlsx"
    wb.save(path)
    return path


async def _sheet_contacts(wb: Workbook, session: AsyncSession, task: Task) -> None:
    ws = wb.active
    ws.title = "Contacts"
    headers = [
        "phone", "username", "telegram_id", "author_name", "telegram_profile_link",
        "source", "source_type", "message_date", "message_link", "text_context",
        "matched_keywords", "category",
    ]
    contacts = await contacts_repo.contacts_for_task(session, task.id)
    rows = []
    for c in contacts:
        occ = await contacts_repo.occurrence_for_contact_task(session, c.id, task.id)
        source = await session.get(Source, c.source_id) if c.source_id else None
        from app.db.models import Message

        message = await session.get(Message, occ.message_id) if occ and occ.message_id else None
        rows.append([
            c.phone or "",
            c.telegram_username or "",
            c.telegram_id or "",
            c.author_name or "",
            c.telegram_profile_link or "",
            (source.title or source.normalized_ref) if source else "",
            source.source_type if source else "",
            format_dt(message.message_date) if message else "",
            message.message_link if message else "",
            (occ.text_context if occ else "") or "",
            ", ".join(occ.matched_keywords) if occ and occ.matched_keywords else "",
            c.category or "",
        ])
    _write_rows(ws, headers, rows)
    _autosize(ws, wrap_columns={10})


async def _sheet_sources(wb: Workbook, session: AsyncSession, task: Task) -> None:
    ws = wb.create_sheet("Sources Stats")
    headers = [
        "source", "source_type", "status", "processed_messages", "found_contacts",
        "duplicate_contacts", "errors_count", "last_processed_message_date", "last_error",
    ]
    task_sources = await tasks_repo.get_task_sources(session, task.id)
    rows = []
    for ts in task_sources:
        source = await session.get(Source, ts.source_id)
        rows.append([
            (source.title or source.normalized_ref) if source else "",
            source.source_type if source else "",
            ts.status,
            ts.processed_messages,
            ts.found_contacts,
            ts.duplicate_contacts,
            ts.errors_count,
            format_dt(source.last_processed_message_date) if source else "",
            ts.last_error or "",
        ])
    _write_rows(ws, headers, rows)
    _autosize(ws, wrap_columns={9})
    _colour_status_column(ws, 3)


def _sheet_summary(wb: Workbook, task: Task) -> None:
    ws = wb.create_sheet("Run Summary")
    stats = task.stats or {}
    period = ""
    if task.period_days:
        period = f"last {task.period_days} days"
    elif task.date_from or task.date_to:
        period = f"{format_dt(task.date_from)} — {format_dt(task.date_to)}"
    headers = ["field", "value"]
    rows = [
        ["task_id", task.id],
        ["task_status", task.status],
        ["started_at", format_dt(task.started_at)],
        ["completed_at", format_dt(task.completed_at)],
        ["period", period],
        ["total_sources", stats.get("total_sources", 0)],
        ["processed_sources", stats.get("processed_sources", 0)],
        ["total_messages", stats.get("total_messages", 0)],
        ["relevant_messages", stats.get("relevant_messages", 0)],
        ["found_contacts", stats.get("found_contacts", 0)],
        ["unique_contacts", stats.get("unique_contacts", 0)],
        ["duplicate_contacts", stats.get("duplicate_contacts", 0)],
        ["errors_count", stats.get("errors_count", 0)],
        ["speed_mode", task.speed_mode],
    ]
    _write_rows(ws, headers, rows)
    _autosize(ws)


async def _sheet_errors(wb: Workbook, session: AsyncSession, task: Task) -> None:
    ws = wb.create_sheet("Errors")
    headers = ["source", "error_type", "error_message", "created_at"]
    errors = await errors_repo.errors_for_task(session, task.id)
    rows = []
    for e in errors:
        source = await session.get(Source, e.source_id) if e.source_id else None
        rows.append([
            (source.normalized_ref if source else ""),
            e.error_type,
            e.error_message,
            format_dt(e.created_at),
        ])
    _write_rows(ws, headers, rows)
    _autosize(ws, wrap_columns={3})


async def _sheet_settings(wb: Workbook, session: AsyncSession, task: Task) -> None:
    ws = wb.create_sheet("Settings")
    cats = await categories_repo.list_categories(session)
    enabled_cats = ", ".join(c.name for c in cats if c.enabled)
    headers = ["field", "value"]
    rows = [
        ["keywords", ", ".join(task.keywords or [])],
        ["negative_keywords", ", ".join(task.negative_keywords or [])],
        ["categories", enabled_cats],
        ["date_from", format_dt(task.date_from)],
        ["date_to", format_dt(task.date_to)],
        ["period_days", task.period_days or ""],
        ["filters", ", ".join(f"{k}={v}" for k, v in (task.filters or {}).items())],
        ["speed_mode", task.speed_mode],
    ]
    _write_rows(ws, headers, rows)
    _autosize(ws, wrap_columns={2})
