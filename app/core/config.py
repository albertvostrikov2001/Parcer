"""Application configuration loaded from environment / .env file."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.paths import BASE_DIR

SpeedMode = Literal["cautious", "normal", "fast"]


class Settings(BaseSettings):
    """Strongly-typed application settings.

    Values are read from environment variables and an optional ``.env`` file.
    Secrets (api_hash, admin password) are never logged or rendered raw in the UI.
    """

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- App ---
    app_env: str = "local"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    secret_key: str = "change_me"

    # --- Admin auth ---
    admin_username: str = "admin"
    admin_password: str = "change_me"

    # --- Telegram ---
    telegram_api_id: int | None = None
    telegram_api_hash: str | None = None
    telegram_phone: str | None = None
    telegram_session_dir: str = "data/sessions"
    telegram_session_name: str = "parser"

    # --- Storage ---
    database_url: str = "sqlite+aiosqlite:///data/db/app.sqlite3"
    export_dir: str = "data/exports"
    log_dir: str = "data/logs"

    # --- Behaviour ---
    default_speed_mode: SpeedMode = "cautious"
    floodwait_max_auto_wait_seconds: int = 300

    # --- Session cookie ---
    session_cookie_name: str = "tcp_session"
    session_max_age: int = 60 * 60 * 12  # 12 hours

    @property
    def session_path(self) -> str:
        """Absolute path (without extension) to the Telethon session file."""
        return str(BASE_DIR / self.telegram_session_dir / self.telegram_session_name)

    def telegram_configured(self) -> bool:
        return bool(self.telegram_api_id and self.telegram_api_hash)

    def masked(self) -> dict[str, str]:
        """Return settings safe to display in the UI (secrets masked)."""

        def mask(value: str | None) -> str:
            if not value:
                return "—"
            text = str(value)
            if len(text) <= 4:
                return "•" * len(text)
            return f"{text[:2]}{'•' * (len(text) - 4)}{text[-2:]}"

        return {
            "app_env": self.app_env,
            "admin_username": self.admin_username,
            "telegram_api_id": mask(str(self.telegram_api_id) if self.telegram_api_id else None),
            "telegram_api_hash": mask(self.telegram_api_hash),
            "telegram_phone": mask(self.telegram_phone),
            "default_speed_mode": self.default_speed_mode,
            "floodwait_max_auto_wait_seconds": str(self.floodwait_max_auto_wait_seconds),
            "database_url": self.database_url,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
