"""Interactive first-run Telegram authorisation.

Run as a module::

    python -m app.services.telegram.auth

Prompts for the login code (and 2FA password if set) on the console and stores
the session file under ``data/sessions/``. Codes and passwords are never logged.
"""

from __future__ import annotations

import asyncio

from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.services.telegram.client import get_client_manager

logger = get_logger(__name__)


async def authorize() -> None:
    setup_logging()
    settings = get_settings()
    if not settings.telegram_configured():
        print("ERROR: set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env first.")
        return
    if not settings.telegram_phone:
        print("ERROR: set TELEGRAM_PHONE in .env (international format, e.g. +79991234567).")
        return

    manager = get_client_manager()
    client = await manager.get_client()

    if await client.is_user_authorized():
        me = await client.get_me()
        print(f"Already authorised as @{getattr(me, 'username', None) or me.id}.")
        await manager.disconnect()
        return

    print(f"Sending login code to {settings.telegram_phone} ...")
    await client.send_code_request(settings.telegram_phone)

    try:
        code = input("Enter the Telegram login code: ").strip()
        try:
            await client.sign_in(settings.telegram_phone, code)
        except Exception as exc:  # 2FA enabled -> needs password
            if "password" in type(exc).__name__.lower() or "SessionPassword" in type(exc).__name__:
                import getpass

                password = getpass.getpass("Two-step password: ")
                await client.sign_in(password=password)
            else:
                raise

        me = await client.get_me()
        username = getattr(me, "username", None)
        print(f"Success! Authorised as @{username or me.id}.")
        logger.info("Telegram authorisation succeeded for user id %s", me.id)
    finally:
        await manager.disconnect()


def main() -> None:
    asyncio.run(authorize())


if __name__ == "__main__":
    main()
