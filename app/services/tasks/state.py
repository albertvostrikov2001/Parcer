"""Per-task runtime control signals (pause / cancel)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field


class CancelledByUser(Exception):
    """Raised inside the runner when the user cancels a task."""


class PausedByUser(Exception):
    """Raised inside the runner when the user pauses a task."""


@dataclass
class TaskControl:
    task_id: int
    _pause: asyncio.Event = field(default_factory=asyncio.Event)
    _cancel: asyncio.Event = field(default_factory=asyncio.Event)

    def request_pause(self) -> None:
        self._pause.set()

    def request_cancel(self) -> None:
        self._cancel.set()

    @property
    def pause_requested(self) -> bool:
        return self._pause.is_set()

    @property
    def cancel_requested(self) -> bool:
        return self._cancel.is_set()

    def checkpoint(self) -> None:
        """Raise if the user requested pause/cancel; call at safe boundaries."""
        if self._cancel.is_set():
            raise CancelledByUser()
        if self._pause.is_set():
            raise PausedByUser()


class ControlRegistry:
    """Tracks control objects for active tasks."""

    def __init__(self) -> None:
        self._controls: dict[int, TaskControl] = {}

    def create(self, task_id: int) -> TaskControl:
        control = TaskControl(task_id=task_id)
        self._controls[task_id] = control
        return control

    def get(self, task_id: int) -> TaskControl | None:
        return self._controls.get(task_id)

    def discard(self, task_id: int) -> None:
        self._controls.pop(task_id, None)
