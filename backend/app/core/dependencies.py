"""Shared FastAPI dependency providers."""

from app.core.clock import Clock, SystemClock
from app.core.config import get_settings


def get_clock() -> Clock:
    """Return the configured business clock."""
    settings = get_settings()
    return SystemClock(timezone_name=settings.business_timezone)
