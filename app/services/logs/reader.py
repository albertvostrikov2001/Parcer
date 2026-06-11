"""Read the tail of the application log file for the Logs page."""

from __future__ import annotations

from collections import deque

from app.core.logging import LOG_FILE
from app.core.paths import LOG_DIR


def read_log_tail(max_lines: int = 200) -> list[str]:
    path = LOG_DIR / LOG_FILE
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            return list(deque(fh, maxlen=max_lines))
    except OSError:
        return []
