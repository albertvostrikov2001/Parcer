"""CSV export of the Contacts sheet for a task."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.paths import EXPORT_DIR, ensure_data_dirs
from app.db.models import Message, Source
from app.db.repositories import contacts as contacts_repo
from app.utils.dates import format_dt

HEADERS = [
    "phone", "username", "telegram_id", "author_name", "telegram_profile_link",
    "source", "source_type", "message_date", "message_link", "text_context",
    "matched_keywords", "category",
]


async def build_csv(session: AsyncSession, task_id: int) -> Path:
    ensure_data_dirs()
    contacts = await contacts_repo.contacts_for_task(session, task_id)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = EXPORT_DIR / f"task_{task_id}_{timestamp}.csv"

    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEADERS)
        for c in contacts:
            occ = await contacts_repo.occurrence_for_contact_task(session, c.id, task_id)
            source = await session.get(Source, c.source_id) if c.source_id else None
            message = (
                await session.get(Message, occ.message_id)
                if occ and occ.message_id
                else None
            )
            writer.writerow([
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
    return path
