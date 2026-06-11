"""In-process asyncio task manager backed by the database queue.

Runs at most one task at a time. The queue is persisted in the DB (task status
``queued``) so pending work survives a restart. On startup any task left in
``running`` is reset to ``paused`` so it can be safely resumed by the user.
"""

from __future__ import annotations

import asyncio

from app.core.logging import get_logger
from app.db.models import TaskStatus
from app.db.repositories import tasks as tasks_repo
from app.db.session import SessionLocal
from app.services.tasks.runner import TaskRunner
from app.services.tasks.state import ControlRegistry

logger = get_logger(__name__)


class TaskManager:
    def __init__(self) -> None:
        self._registry = ControlRegistry()
        self._worker: asyncio.Task | None = None
        self._wakeup = asyncio.Event()
        self._current_task_id: int | None = None
        self._running = False

    # ----- lifecycle -----
    async def start(self) -> None:
        if self._worker is not None:
            return
        self._running = True
        async with SessionLocal() as session:
            reset = await tasks_repo.reset_running_to_paused(session)
            await session.commit()
        if reset:
            logger.info("Reset %d interrupted running task(s) to paused", reset)
        self._worker = asyncio.create_task(self._loop(), name="task-worker")
        logger.info("Task manager started")

    async def stop(self) -> None:
        self._running = False
        self._wakeup.set()
        if self._worker is not None:
            self._worker.cancel()
            try:
                await self._worker
            except asyncio.CancelledError:
                pass
            self._worker = None

    def notify(self) -> None:
        """Wake the worker to pick up newly queued work."""
        self._wakeup.set()

    # ----- queue control -----
    async def enqueue(self, task_id: int) -> None:
        async with SessionLocal() as session:
            await tasks_repo.set_status(session, task_id, TaskStatus.queued.value)
            await session.commit()
        self.notify()

    async def pause(self, task_id: int) -> bool:
        control = self._registry.get(task_id)
        if control and self._current_task_id == task_id:
            control.request_pause()
            return True
        # Not currently running: if queued, drop back to created/paused.
        async with SessionLocal() as session:
            task = await tasks_repo.get_task(session, task_id)
            if task and task.status == TaskStatus.queued.value:
                await tasks_repo.set_status(session, task_id, TaskStatus.paused.value)
                await session.commit()
                return True
        return False

    async def resume(self, task_id: int) -> bool:
        async with SessionLocal() as session:
            task = await tasks_repo.get_task(session, task_id)
            if task is None:
                return False
            if task.status in {TaskStatus.paused.value, TaskStatus.created.value}:
                await tasks_repo.set_status(session, task_id, TaskStatus.queued.value)
                await session.commit()
                self.notify()
                return True
        return False

    async def cancel(self, task_id: int) -> bool:
        control = self._registry.get(task_id)
        if control and self._current_task_id == task_id:
            control.request_cancel()
            return True
        async with SessionLocal() as session:
            task = await tasks_repo.get_task(session, task_id)
            if task and task.status in {
                TaskStatus.queued.value,
                TaskStatus.paused.value,
                TaskStatus.created.value,
            }:
                await tasks_repo.set_status(session, task_id, TaskStatus.cancelled.value)
                await session.commit()
                return True
        return False

    async def retry(self, task_id: int) -> bool:
        """Re-queue a failed/cancelled/completed task; failed sources retried."""
        async with SessionLocal() as session:
            task = await tasks_repo.get_task(session, task_id)
            if task is None:
                return False
            task.error_message = None
            await tasks_repo.set_status(session, task_id, TaskStatus.queued.value)
            await session.commit()
        self.notify()
        return True

    @property
    def current_task_id(self) -> int | None:
        return self._current_task_id

    # ----- worker loop -----
    async def _loop(self) -> None:
        while self._running:
            task_id = await self._take_next()
            if task_id is None:
                self._wakeup.clear()
                try:
                    await asyncio.wait_for(self._wakeup.wait(), timeout=5.0)
                except TimeoutError:
                    pass
                continue
            await self._run_one(task_id)

    async def _take_next(self) -> int | None:
        async with SessionLocal() as session:
            task = await tasks_repo.next_queued_task(session)
            return task.id if task else None

    async def _run_one(self, task_id: int) -> None:
        self._current_task_id = task_id
        control = self._registry.create(task_id)
        runner = TaskRunner(SessionLocal, control)
        try:
            status = await runner.run(task_id)
            logger.info("Task %s finished with status=%s", task_id, status)
        except Exception:  # noqa: BLE001
            logger.exception("Unhandled error running task %s", task_id)
        finally:
            self._registry.discard(task_id)
            self._current_task_id = None


_manager: TaskManager | None = None


def get_task_manager() -> TaskManager:
    global _manager
    if _manager is None:
        _manager = TaskManager()
    return _manager
