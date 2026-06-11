"""Filesystem paths used across the application.

All runtime data lives under ``data/`` so it can be mounted as a single
Docker volume and excluded from version control.
"""

from __future__ import annotations

from pathlib import Path

# Project root = two levels up from this file (app/core/paths.py -> project root).
BASE_DIR: Path = Path(__file__).resolve().parents[2]

DATA_DIR: Path = BASE_DIR / "data"
DB_DIR: Path = DATA_DIR / "db"
EXPORT_DIR: Path = DATA_DIR / "exports"
SESSION_DIR: Path = DATA_DIR / "sessions"
LOG_DIR: Path = DATA_DIR / "logs"

WEB_DIR: Path = BASE_DIR / "app" / "web"
TEMPLATES_DIR: Path = WEB_DIR / "templates"
STATIC_DIR: Path = WEB_DIR / "static"


def ensure_data_dirs() -> None:
    """Create all runtime data directories if they do not yet exist."""
    for directory in (DATA_DIR, DB_DIR, EXPORT_DIR, SESSION_DIR, LOG_DIR):
        directory.mkdir(parents=True, exist_ok=True)
