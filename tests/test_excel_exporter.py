import pytest
from openpyxl import load_workbook

from app.db.models import Contact, ContactOccurrence, Source, Task, TaskSource, TaskStatus
from app.services.export.csv_exporter import build_csv
from app.services.export.excel_exporter import build_workbook


async def _seed_task(session) -> int:
    task = Task(
        title="Test",
        status=TaskStatus.completed.value,
        keywords=["продам"],
        negative_keywords=["спам"],
        speed_mode="normal",
        period_days=30,
        stats={"total_sources": 1, "found_contacts": 1, "total_messages": 5},
        filters={"require_russian": True},
    )
    session.add(task)
    await session.flush()

    source = Source(raw_input="@x", normalized_ref="x", source_type="channel", title="Канал X")
    session.add(source)
    await session.flush()

    session.add(TaskSource(task_id=task.id, source_id=source.id, status="ok", processed_messages=5, found_contacts=1))

    contact = Contact(
        telegram_username="ivan", telegram_id=1001, phone="+79991234567",
        author_name="Иван", source_id=source.id, first_seen_task_id=task.id, category="продавец",
    )
    session.add(contact)
    await session.flush()
    session.add(ContactOccurrence(
        contact_id=contact.id, task_id=task.id, source_id=source.id,
        text_context="Продам диван", matched_keywords=["продам"], category="продавец",
    ))
    await session.commit()
    return task.id


@pytest.mark.asyncio
async def test_excel_export_has_all_sheets(db_session):
    task_id = await _seed_task(db_session)
    path = await build_workbook(db_session, task_id)
    assert path.exists()

    wb = load_workbook(path)
    assert wb.sheetnames == ["Contacts", "Sources Stats", "Run Summary", "Errors", "Settings"]

    contacts = wb["Contacts"]
    headers = [c.value for c in contacts[1]]
    assert "phone" in headers and "username" in headers and "category" in headers
    # Frozen header + autofilter set.
    assert contacts.freeze_panes == "A2"
    assert contacts.auto_filter.ref is not None
    # The seeded contact row is present.
    assert contacts.max_row == 2
    path.unlink()


@pytest.mark.asyncio
async def test_csv_export(db_session):
    task_id = await _seed_task(db_session)
    path = await build_csv(db_session, task_id)
    assert path.exists()
    text = path.read_text(encoding="utf-8-sig")
    assert "phone" in text
    assert "+79991234567" in text
    path.unlink()
