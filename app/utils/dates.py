"""Date helpers (always timezone-aware UTC)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta


def utcnow() -> datetime:
    return datetime.now(UTC)


def days_ago(days: int) -> datetime:
    return utcnow() - timedelta(days=days)


def ensure_aware(dt: datetime | None) -> datetime | None:
    """Attach UTC tzinfo to naive datetimes; pass through aware ones."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def format_dt(dt: datetime | None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    dt = ensure_aware(dt)
    return dt.strftime(fmt) if dt else ""


def resolve_range(
    period_days: int | None,
    date_from: datetime | None,
    date_to: datetime | None,
) -> tuple[datetime | None, datetime | None]:
    """Resolve an effective (from, to) range.

    An explicit date range takes precedence over ``period_days``.
    """
    date_from = ensure_aware(date_from)
    date_to = ensure_aware(date_to)
    if date_from or date_to:
        return date_from, date_to
    if period_days and period_days > 0:
        return days_ago(period_days), None
    return None, None
