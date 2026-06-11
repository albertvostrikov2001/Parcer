"""Centralised logging configuration with secret redaction and rotation."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler

from app.core.paths import LOG_DIR, ensure_data_dirs

LOG_FILE = "app.log"

# Patterns that should never appear in logs even if accidentally passed in.
_REDACT_PATTERNS = [
    re.compile(r"(api_hash['\"=:\s]+)([0-9a-f]{16,})", re.IGNORECASE),
    re.compile(r"(password['\"=:\s]+)(\S+)", re.IGNORECASE),
    re.compile(r"(session['\"=:\s]+)([A-Za-z0-9+/=]{20,})", re.IGNORECASE),
    re.compile(r"\b(\d{5,6})\b(?=.*(?:code|otp|login))", re.IGNORECASE),
]

_configured = False


class RedactingFilter(logging.Filter):
    """Filter that scrubs known secret shapes from log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            record.args = tuple(
                self._redact(a) if isinstance(a, str) else a for a in record.args
            )
        return True

    @staticmethod
    def _redact(text: str) -> str:
        for pattern in _REDACT_PATTERNS:
            text = pattern.sub(lambda m: f"{m.group(1)}***", text)
        return text


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logging once: console + rotating file, with redaction."""
    global _configured
    if _configured:
        return

    ensure_data_dirs()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    redactor = RedactingFilter()

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.addFilter(redactor)

    file_handler = RotatingFileHandler(
        LOG_DIR / LOG_FILE,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redactor)

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(console)
    root.addHandler(file_handler)

    # Telethon is chatty; keep it at WARNING unless debugging.
    logging.getLogger("telethon").setLevel(logging.WARNING)
    _configured = True


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
