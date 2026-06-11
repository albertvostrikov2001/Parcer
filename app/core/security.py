"""Admin authentication helpers (single-user, cookie session)."""

from __future__ import annotations

import hmac

from fastapi import Request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.core.config import get_settings


def _serializer() -> URLSafeTimedSerializer:
    settings = get_settings()
    return URLSafeTimedSerializer(settings.secret_key, salt="tcp-auth")


def verify_credentials(username: str, password: str) -> bool:
    """Constant-time comparison against admin credentials from settings."""
    settings = get_settings()
    user_ok = hmac.compare_digest(username, settings.admin_username)
    pass_ok = hmac.compare_digest(password, settings.admin_password)
    return user_ok and pass_ok


def create_session_token(username: str) -> str:
    return _serializer().dumps({"u": username})


def read_session_token(token: str) -> str | None:
    settings = get_settings()
    try:
        data = _serializer().loads(token, max_age=settings.session_max_age)
    except (BadSignature, Exception):  # noqa: BLE001 - any failure means invalid
        return None
    return data.get("u")


def get_current_user(request: Request) -> str | None:
    """Return the logged-in username from the request cookie, if valid."""
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None
    return read_session_token(token)


def is_authenticated(request: Request) -> bool:
    return get_current_user(request) is not None
