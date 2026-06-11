import pytest

from app.services.parsing.deduplicator import (
    ContactCandidate,
    dedup_key,
    upsert_contact,
)


def test_dedup_key_priority():
    assert dedup_key(ContactCandidate(telegram_id=5, telegram_username="a")) == ("id", "5")
    assert dedup_key(ContactCandidate(telegram_username="a")) == ("username", "a")
    assert dedup_key(ContactCandidate(phone="+79991234567")) == ("phone", "+79991234567")
    assert dedup_key(ContactCandidate()) is None


@pytest.mark.asyncio
async def test_upsert_new_then_duplicate_by_id(db_session):
    c1 = ContactCandidate(telegram_id=1001, telegram_username="ivan", task_id=1)
    contact, is_new = await upsert_contact(db_session, c1)
    await db_session.commit()
    assert is_new

    # Same telegram_id -> duplicate, no new row.
    c2 = ContactCandidate(telegram_id=1001, phone="+79991234567", task_id=2)
    contact2, is_new2 = await upsert_contact(db_session, c2)
    await db_session.commit()
    assert not is_new2
    assert contact2.id == contact.id
    # Phone enriched on the existing contact.
    assert contact2.phone == "+79991234567"


@pytest.mark.asyncio
async def test_dedup_by_username(db_session):
    await upsert_contact(db_session, ContactCandidate(telegram_username="seller", task_id=1))
    await db_session.commit()
    _, is_new = await upsert_contact(db_session, ContactCandidate(telegram_username="seller", task_id=1))
    await db_session.commit()
    assert not is_new


@pytest.mark.asyncio
async def test_dedup_by_phone(db_session):
    await upsert_contact(db_session, ContactCandidate(phone="+79990000000", task_id=1))
    await db_session.commit()
    _, is_new = await upsert_contact(db_session, ContactCandidate(phone="+79990000000", task_id=1))
    await db_session.commit()
    assert not is_new


@pytest.mark.asyncio
async def test_unidentifiable_contact_raises(db_session):
    with pytest.raises(ValueError):
        await upsert_contact(db_session, ContactCandidate(author_name="No id"))
