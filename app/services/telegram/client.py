"""Telethon client lifecycle management (single shared client)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

try:  # Telethon is optional at import time so tests run without it installed.
    from telethon import TelegramClient
except ImportError:  # pragma: no cover
    TelegramClient = None  # type: ignore[assignment]


class TelegramClientManager:
    """Owns a single TelegramClient instance shared across the app."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client: TelegramClient | None = None
        self._lock = asyncio.Lock()

    @property
    def session_file(self) -> Path:
        return Path(self._settings.session_path + ".session")

    def session_exists(self) -> bool:
        return self.session_file.exists()

    def _build_client(self) -> TelegramClient:
        if TelegramClient is None:  # pragma: no cover
            raise RuntimeError("Telethon is not installed")
        if not self._settings.telegram_configured():
            raise RuntimeError("TELEGRAM_API_ID / TELEGRAM_API_HASH are not configured")
        Path(self._settings.session_path).parent.mkdir(parents=True, exist_ok=True)
        return TelegramClient(
            self._settings.session_path,
            int(self._settings.telegram_api_id),  # type: ignore[arg-type]
            self._settings.telegram_api_hash,  # type: ignore[arg-type]
        )

    async def get_client(self) -> TelegramClient:
        """Return a connected client, creating/connecting it if needed."""
        async with self._lock:
            if self._client is None:
                self._client = self._build_client()
            if not self._client.is_connected():
                await self._client.connect()
            return self._client

    async def is_authorized(self) -> bool:
        """Check Telegram authorisation without raising on missing config."""
        if not self._settings.telegram_configured() or not self.session_exists():
            return False
        try:
            client = await self.get_client()
            return await client.is_user_authorized()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Authorisation check failed: %s", type(exc).__name__)
            return False

    async def disconnect(self) -> None:
        async with self._lock:
            if self._client is not None and self._client.is_connected():
                await self._client.disconnect()


_manager: TelegramClientManager | None = None


def get_client_manager() -> TelegramClientManager:
    global _manager
    if _manager is None:
        _manager = TelegramClientManager()
    return _manager
