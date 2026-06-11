import pytest

from app.db.repositories import errors as errors_repo
from app.services.parsing.source_parser import parse_source
from app.services.telegram.source_resolver import SourceResolutionError


def test_invalid_source_does_not_raise():
    # Parsing a broken line returns an invalid result rather than throwing.
    result = parse_source("###broken###")
    assert result.valid is False
    assert result.error is not None


def test_source_resolution_error_carries_type():
    err = SourceResolutionError("private", "private")
    assert err.error_type == "private"


@pytest.mark.asyncio
async def test_error_logged_to_db(db_session):
    await errors_repo.log_error(
        db_session,
        error_type="resolve_error",
        error_message="channel is private",
        task_id=1,
        source_id=2,
    )
    await db_session.commit()
    rows = await errors_repo.recent_errors(db_session, limit=10)
    assert len(rows) == 1
    assert rows[0].error_type == "resolve_error"


@pytest.mark.asyncio
async def test_error_message_truncated(db_session):
    long_msg = "x" * 5000
    err = await errors_repo.log_error(
        db_session, error_type="t", error_message=long_msg
    )
    await db_session.commit()
    assert len(err.error_message) <= 2000


@pytest.mark.asyncio
async def test_traceback_captured(db_session):
    try:
        raise ValueError("boom")
    except ValueError as exc:
        err = await errors_repo.log_error(
            db_session, error_type="task_error", error_message=str(exc), exc=exc
        )
    await db_session.commit()
    assert "ValueError" in (err.traceback_short or "")
