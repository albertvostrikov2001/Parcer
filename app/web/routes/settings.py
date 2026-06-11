"""Settings route: Telegram auth status and masked configuration."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.core.config import get_settings
from app.services.telegram.client import get_client_manager
from app.web.deps import CurrentUser, templates

router = APIRouter()


@router.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request, user: str = CurrentUser):
    settings = get_settings()
    manager = get_client_manager()

    session_exists = manager.session_exists()
    authorized = False
    if settings.telegram_configured() and session_exists:
        authorized = await manager.is_authorized()

    context = {
        "request": request,
        "user": user,
        "active": "settings",
        "telegram_configured": settings.telegram_configured(),
        "session_exists": session_exists,
        "authorized": authorized,
        "session_path": str(manager.session_file),
        "masked": settings.masked(),
        "speed_mode": settings.default_speed_mode,
        "floodwait_threshold": settings.floodwait_max_auto_wait_seconds,
        "export_dir": settings.export_dir,
        "log_dir": settings.log_dir,
    }
    return templates.TemplateResponse(request, "settings.html", context)
