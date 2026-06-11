"""Shared web dependencies: templates and auth guard."""

from __future__ import annotations

from fastapi import Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.paths import TEMPLATES_DIR
from app.core.security import get_current_user

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


class RequireLogin(Exception):
    """Raised by the auth dependency to trigger a redirect to /login."""


def require_user(request: Request) -> str:
    user = get_current_user(request)
    if user is None:
        raise RequireLogin()
    return user


CurrentUser = Depends(require_user)


def redirect_to_login() -> RedirectResponse:
    return RedirectResponse(url="/login", status_code=303)
