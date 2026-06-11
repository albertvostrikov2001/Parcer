
import pytest

from app.services.parsing.classifier import CategoryRule
from app.services.parsing.filters import FilterConfig
from app.services.parsing.message_processor import process_message
from app.services.telegram.collector import iter_messages, speed_profile
from tests.fixtures.telegram_messages import SAMPLE_MESSAGES, FakeClient, FakeEntity

RULES = [
    CategoryRule("продавец", ["продам", "продаю"], 1.2),
    CategoryRule("недвижимость", ["квартира", "аренда", "сдаю"], 1.0),
    CategoryRule("другое", [], 0.1),
]


@pytest.mark.asyncio
async def test_iter_messages_yields_rawmessages():
    client = FakeClient()
    entity = FakeEntity()
    collected = []
    async for raw in iter_messages(
        client, entity, username="test_channel", min_date=None, max_date=None
    ):
        collected.append(raw)
    assert len(collected) == len(SAMPLE_MESSAGES)
    # message_link built from username.
    assert collected[0].message_link.startswith("https://t.me/test_channel/")


@pytest.mark.asyncio
async def test_iter_messages_offset_resume():
    client = FakeClient()
    entity = FakeEntity()
    collected = [
        raw
        async for raw in iter_messages(
            client, entity, username="c", min_date=None, max_date=None, offset_id=103
        )
    ]
    ids = {r.telegram_message_id for r in collected}
    assert max(ids) < 103  # only older messages returned


@pytest.mark.asyncio
async def test_pipeline_over_mock_messages():
    client = FakeClient()
    entity = FakeEntity()
    cfg = FilterConfig(keywords=["продам", "сдаю", "ищу"], require_russian=True)
    relevant = 0
    contacts = 0
    async for raw in iter_messages(client, entity, username="c", min_date=None, max_date=None):
        processed = process_message(raw, cfg, RULES)
        if processed.is_relevant:
            relevant += 1
            contacts += len(processed.contacts)
    # The english spam message must be filtered out.
    assert relevant == 3
    assert contacts > 0


def test_speed_profiles():
    assert speed_profile("cautious")["per_source_delay"] > speed_profile("fast")["per_source_delay"]
    assert speed_profile("unknown") == speed_profile("cautious")
