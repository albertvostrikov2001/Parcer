"""Sample Telegram messages and a fake Telethon client for tests."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass
class FakeSender:
    id: int
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    title: str | None = None


@dataclass
class FakeMessage:
    id: int
    message: str
    date: datetime
    _sender: FakeSender | None = None
    sender_id: int | None = None

    async def get_sender(self):
        return self._sender


def _dt(day: int) -> datetime:
    return datetime(2026, 5, day, 12, 0, tzinfo=UTC)


SAMPLE_MESSAGES: list[FakeMessage] = [
    FakeMessage(
        id=101,
        message="Продам диван, цена 5000. Пишите +7 999 123-45-67 или @seller_ivan",
        date=_dt(10),
        _sender=FakeSender(id=1001, username="seller_ivan", first_name="Иван"),
        sender_id=1001,
    ),
    FakeMessage(
        id=102,
        message="Ищу мастера по ремонту, район центр. Звоните 8 (999) 765-43-21",
        date=_dt(11),
        _sender=FakeSender(id=1002, username="client_anna", first_name="Анна"),
        sender_id=1002,
    ),
    FakeMessage(
        id=103,
        message="Casino best bonus, click here www.spam.example",  # not russian
        date=_dt(12),
        _sender=FakeSender(id=1003, username="spammer", first_name="Bot"),
        sender_id=1003,
    ),
    FakeMessage(
        id=104,
        message="Сдаю квартиру, аренда 30000 в месяц, контакт @realtor_pro",
        date=_dt(13),
        _sender=FakeSender(id=1004, username="realtor_pro", first_name="Пётр"),
        sender_id=1004,
    ),
    FakeMessage(
        id=105,
        message="Просто болтаю ни о чём, без контактов",
        date=_dt(14),
        _sender=FakeSender(id=1005, username="chatter", first_name="Олег"),
        sender_id=1005,
    ),
]


class FakeEntity:
    def __init__(self, entity_id=555, username="test_channel", title="Test Channel"):
        self.id = entity_id
        self.username = username
        self.title = title
        self.megagroup = False


class FakeClient:
    """Minimal async stand-in for telethon.TelegramClient."""

    def __init__(self, messages: list[FakeMessage] | None = None):
        self._messages = messages if messages is not None else SAMPLE_MESSAGES
        self._authorized = True

    async def is_user_authorized(self):
        return self._authorized

    async def iter_messages(self, entity, offset_id: int = 0, **kwargs):
        # Newest first; respect offset_id (return ids strictly below it).
        ordered = sorted(self._messages, key=lambda m: m.id, reverse=True)
        for msg in ordered:
            if offset_id and msg.id >= offset_id:
                continue
            yield msg

    async def get_entity(self, ref):
        return FakeEntity()
