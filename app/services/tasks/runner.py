"""Execute a single parsing task end to end.

Resolves each source, streams its messages, applies the processing pipeline,
persists contacts/messages/occurrences with deduplication, updates progress
incrementally and survives per-source errors, FloodWait, pause and cancel.
"""

from __future__ import annotations

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models import SourceStatus, Task, TaskSource, TaskStatus
from app.db.repositories import categories as categories_repo
from app.db.repositories import contacts as contacts_repo
from app.db.repositories import errors as errors_repo
from app.db.repositories import messages as messages_repo
from app.db.repositories import sources as sources_repo
from app.db.repositories import tasks as tasks_repo
from app.services.parsing.deduplicator import ContactCandidate, upsert_contact
from app.services.parsing.filters import FilterConfig
from app.services.parsing.message_processor import (
    ProcessedContact,
    context_snippet,
    process_message,
)
from app.services.parsing.source_parser import parse_source
from app.services.tasks.state import CancelledByUser, PausedByUser, TaskControl
from app.services.telegram.client import get_client_manager
from app.services.telegram.collector import iter_messages, speed_profile
from app.services.telegram.source_resolver import (
    SourceResolutionError,
    maybe_join,
    resolve_source,
)
from app.utils.dates import resolve_range, utcnow

logger = get_logger(__name__)

CHECKPOINT_EVERY = 25  # messages between pause/cancel checks & stat flushes


def _build_filter_config(task: Task) -> FilterConfig:
    f = task.filters or {}
    return FilterConfig(
        keywords=list(task.keywords or []),
        negative_keywords=list(task.negative_keywords or []),
        require_russian=bool(f.get("require_russian", False)),
        russian_threshold=float(f.get("russian_threshold", 0.3)),
        require_phone=bool(f.get("require_phone", False)),
        require_username=bool(f.get("require_username", False)),
        source_types=list(f.get("source_types", [])),
        parse_comments=bool(f.get("parse_comments", True)),
    )


def _empty_stats() -> dict:
    return {
        "total_sources": 0,
        "processed_sources": 0,
        "total_messages": 0,
        "relevant_messages": 0,
        "found_contacts": 0,
        "unique_contacts": 0,
        "duplicate_contacts": 0,
        "errors_count": 0,
    }


class TaskRunner:
    def __init__(self, session_factory, control: TaskControl) -> None:
        self._session_factory = session_factory
        self._control = control
        self._settings = get_settings()

    async def run(self, task_id: int) -> str:
        """Run the task and return its final status."""
        async with self._session_factory() as session:
            task = await tasks_repo.get_task(session, task_id)
            if task is None:
                return TaskStatus.failed.value
            await tasks_repo.set_status(session, task_id, TaskStatus.running.value)
            await session.commit()

            rules = await categories_repo.enabled_rules(session)
            filter_cfg = _build_filter_config(task)
            date_from, date_to = resolve_range(task.period_days, task.date_from, task.date_to)
            filter_cfg.date_from, filter_cfg.date_to = date_from, date_to
            profile = speed_profile(task.speed_mode)
            task_sources = await tasks_repo.get_task_sources(session, task_id)

            stats = task.stats or _empty_stats()
            stats["total_sources"] = len(task_sources)

        manager = get_client_manager()
        try:
            client = await manager.get_client()
            if not await client.is_user_authorized():
                await self._fail(task_id, "Telegram account is not authorised")
                return TaskStatus.failed.value
        except Exception as exc:  # noqa: BLE001
            await self._log_and_fail(task_id, "auth_error", exc)
            return TaskStatus.failed.value

        try:
            for ts in task_sources:
                self._control.checkpoint()
                if ts.status == SourceStatus.ok.value:
                    stats["processed_sources"] += 1
                    continue
                await self._process_source(
                    client, task_id, ts, filter_cfg, rules, date_from, date_to, profile, stats
                )
                stats["processed_sources"] += 1
                await self._flush_stats(task_id, stats)
                await asyncio.sleep(profile["per_source_delay"])

        except PausedByUser:
            await self._set_status(task_id, TaskStatus.paused.value, stats)
            return TaskStatus.paused.value
        except CancelledByUser:
            await self._set_status(task_id, TaskStatus.cancelled.value, stats)
            return TaskStatus.cancelled.value
        except Exception as exc:  # noqa: BLE001
            await self._log_and_fail(task_id, "task_error", exc, stats=stats)
            return TaskStatus.failed.value

        await self._set_status(task_id, TaskStatus.completed.value, stats)
        return TaskStatus.completed.value

    async def _process_source(
        self, client, task_id, ts: TaskSource, filter_cfg, rules, date_from, date_to, profile, stats
    ) -> None:
        from app.db.models import Source

        async with self._session_factory() as session:
            source = await session.get(Source, ts.source_id)
            db_ts = await session.get(TaskSource, ts.id)
            db_ts.status = SourceStatus.pending.value
            db_ts.started_at = utcnow()
            await session.commit()
            normalized_ref = source.normalized_ref
            raw_input = source.raw_input
            # Resume from the last processed message only if THIS task-source was
            # already partially processed (crash/pause mid-run). For a fresh
            # task-source start from the newest message (offset 0) so a
            # date-bounded scan is not skipped by another task's progress.
            resume_offset = (
                source.last_processed_message_id or 0
                if db_ts.processed_messages > 0
                else 0
            )

        kind = parse_source(raw_input or normalized_ref).kind

        # --- Resolve entity ---
        try:
            resolved = await resolve_source(client, normalized_ref, kind)
            await maybe_join(client, resolved.entity, resolved.source_type)
            if resolved.comments_entity is not None:
                # Join the linked discussion group so its comments are readable.
                await maybe_join(client, resolved.comments_entity, "chat")
        except SourceResolutionError as exc:
            await self._record_source_error(
                task_id, ts, source_status=exc.error_type, error_type=exc.error_type, exc=exc
            )
            return
        except Exception as exc:  # noqa: BLE001 - FloodWait or unexpected
            handled = await self._handle_floodwait(exc)
            if handled:
                # Re-raise pause/cancel handled inside; otherwise record error.
                pass
            await self._record_source_error(
                task_id, ts, source_status=SourceStatus.error.value,
                error_type="resolve_error", exc=exc,
            )
            return

        # Persist resolved metadata.
        async with self._session_factory() as session:
            await sources_repo.update_source_status(
                session, ts.source_id,
                status=SourceStatus.ok.value,
                title=resolved.title,
                username=resolved.username,
                source_type=resolved.source_type,
            )
            await session.commit()

        # Choose what to iterate: for a channel with a linked discussion group
        # and comments enabled, parse the comments (where commenters live);
        # otherwise parse the entity itself.
        if resolved.comments_entity is not None and filter_cfg.parse_comments:
            iter_entity = resolved.comments_entity
            iter_username = getattr(resolved.comments_entity, "username", None)
            logger.info(
                "Source %s: parsing comments from linked group %r",
                ts.source_id, resolved.comments_title,
            )
        else:
            iter_entity = resolved.entity
            iter_username = resolved.username

        # --- Stream messages ---
        seen_in_source = 0
        try:
            message_iter = iter_messages(
                client, iter_entity,
                username=iter_username,
                min_date=date_from, max_date=date_to,
                offset_id=resume_offset,
            )
            async for raw in message_iter:
                seen_in_source += 1
                stats["total_messages"] += 1

                processed = process_message(raw, filter_cfg, rules)
                await self._persist_message(task_id, ts, source, processed, stats)

                if seen_in_source % CHECKPOINT_EVERY == 0:
                    await self._save_source_progress(ts.source_id, raw.telegram_message_id, raw.date)
                    await self._flush_stats(task_id, stats)
                    self._control.checkpoint()

        except (PausedByUser, CancelledByUser):
            await self._save_source_progress_last(ts.source_id)
            raise
        except Exception as exc:  # noqa: BLE001
            if await self._handle_floodwait(exc):
                raise PausedByUser() from exc
            await self._record_source_error(
                task_id, ts, source_status=SourceStatus.error.value,
                error_type="collect_error", exc=exc,
            )
            return

        # Mark source completed.
        async with self._session_factory() as session:
            db_ts = await session.get(TaskSource, ts.id)
            db_ts.status = SourceStatus.ok.value
            db_ts.completed_at = utcnow()
            await session.commit()

    async def _persist_message(self, task_id, ts, source, processed, stats) -> None:
        if not processed.is_relevant:
            return
        stats["relevant_messages"] += 1
        async with self._session_factory() as session:
            msg = await messages_repo.add_message(
                session,
                telegram_message_id=processed.raw.telegram_message_id,
                source_id=ts.source_id,
                task_id=task_id,
                author_id=processed.raw.author_id,
                author_username=processed.raw.author_username,
                author_name=processed.raw.author_name,
                message_date=processed.raw.date,
                text=processed.raw.text,
                is_relevant=True,
                matched_keywords=processed.matched_keywords,
                matched_negative_keywords=processed.matched_negative,
                category=processed.category,
                message_link=processed.raw.message_link,
            )

            db_ts = await session.get(TaskSource, ts.id)
            db_ts.processed_messages += 1

            for pc in processed.contacts:
                await self._persist_contact(
                    session, task_id, ts, source, processed, msg, pc, db_ts, stats
                )
            await session.commit()

    async def _persist_contact(
        self, session: AsyncSession, task_id, ts, source, processed, msg, pc: ProcessedContact, db_ts, stats
    ) -> None:
        candidate = ContactCandidate(
            telegram_id=pc.telegram_id,
            telegram_username=pc.telegram_username,
            phone=pc.phone,
            author_name=pc.author_name,
            profile_link=pc.profile_link,
            source_id=ts.source_id,
            category=processed.category,
            task_id=task_id,
            message_id=msg.id,
        )
        try:
            contact, is_new = await upsert_contact(session, candidate)
        except ValueError:
            return

        existing_occ = await contacts_repo.occurrence_for_contact_task(
            session, contact.id, task_id
        )
        if existing_occ is None:
            await contacts_repo.add_occurrence(
                session,
                contact_id=contact.id,
                task_id=task_id,
                source_id=ts.source_id,
                message_id=msg.id,
                text_context=context_snippet(processed.raw.text),
                matched_keywords=processed.matched_keywords,
                category=processed.category,
            )

        if is_new:
            stats["found_contacts"] += 1
            stats["unique_contacts"] += 1
            db_ts.found_contacts += 1
        else:
            stats["duplicate_contacts"] += 1
            db_ts.duplicate_contacts += 1

    # ----- progress / status helpers -----
    async def _save_source_progress(self, source_id, message_id, message_date) -> None:
        async with self._session_factory() as session:
            await sources_repo.update_source_status(
                session, source_id,
                last_message_id=message_id, last_message_date=message_date,
            )
            await session.commit()

    async def _save_source_progress_last(self, source_id) -> None:
        # Progress is already saved at checkpoints; nothing extra needed.
        return

    async def _flush_stats(self, task_id, stats) -> None:
        async with self._session_factory() as session:
            await tasks_repo.update_stats(session, task_id, dict(stats))
            await session.commit()

    async def _set_status(self, task_id, status, stats) -> None:
        async with self._session_factory() as session:
            await tasks_repo.update_stats(session, task_id, dict(stats))
            await tasks_repo.set_status(session, task_id, status)
            await session.commit()

    async def _fail(self, task_id, message) -> None:
        async with self._session_factory() as session:
            task = await tasks_repo.get_task(session, task_id)
            if task:
                task.error_message = message[:2000]
            await tasks_repo.set_status(session, task_id, TaskStatus.failed.value)
            await session.commit()

    async def _log_and_fail(self, task_id, error_type, exc, stats: dict | None = None) -> None:
        logger.exception("Task %s failed: %s", task_id, type(exc).__name__)
        async with self._session_factory() as session:
            await errors_repo.log_error(
                session, error_type=error_type, error_message=str(exc),
                task_id=task_id, exc=exc,
            )
            task = await tasks_repo.get_task(session, task_id)
            if task:
                task.error_message = str(exc)[:2000]
                if stats:
                    task.stats = dict(stats)
            await tasks_repo.set_status(session, task_id, TaskStatus.failed.value)
            await session.commit()

    async def _record_source_error(
        self, task_id, ts, *, source_status, error_type, exc
    ) -> None:
        logger.warning("Source %s error (%s): %s", ts.source_id, error_type, exc)
        async with self._session_factory() as session:
            await sources_repo.update_source_status(session, ts.source_id, status=source_status)
            db_ts = await session.get(TaskSource, ts.id)
            db_ts.status = source_status
            db_ts.errors_count += 1
            db_ts.last_error = str(exc)[:2000]
            db_ts.completed_at = utcnow()
            await errors_repo.log_error(
                session, error_type=error_type, error_message=str(exc),
                task_id=task_id, source_id=ts.source_id, exc=exc,
            )
            await session.commit()

    async def _handle_floodwait(self, exc) -> bool:
        """If exc is FloodWait: wait if reasonable, else signal pause.

        Returns True if the task should pause (wait too long).
        """
        seconds = getattr(exc, "seconds", None)
        if seconds is None and type(exc).__name__ != "FloodWaitError":
            return False
        seconds = int(seconds or 0)
        threshold = self._settings.floodwait_max_auto_wait_seconds
        if seconds <= threshold:
            logger.info("FloodWait %ss <= %ss, waiting automatically", seconds, threshold)
            await asyncio.sleep(seconds + 1)
            return False
        logger.warning("FloodWait %ss > %ss threshold, pausing task", seconds, threshold)
        return True
