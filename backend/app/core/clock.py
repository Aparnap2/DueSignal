"""Injectable clock abstraction for deterministic business date/time logic."""

from datetime import UTC, date, datetime
from typing import Protocol
from zoneinfo import ZoneInfo


class Clock(Protocol):
    """Protocol for obtaining current UTC datetime and business date."""

    def now_utc(self) -> datetime:
        """Return current timezone-aware UTC datetime."""
        ...

    def today_business(self) -> date:
        """Return current business date in the configured business timezone."""
        ...


class SystemClock:
    """Production clock backed by the system clock and configured timezone."""

    def __init__(self, timezone_name: str = "America/New_York") -> None:
        self._tz = ZoneInfo(timezone_name)

    def now_utc(self) -> datetime:
        """Return current UTC datetime."""
        return datetime.now(tz=UTC)

    def today_business(self) -> date:
        """Return current date in the configured business timezone."""
        return datetime.now(tz=self._tz).date()


class FixedClock:
    """Deterministic clock for unit and integration tests."""

    def __init__(self, fixed_utc: datetime, timezone_name: str = "America/New_York") -> None:
        if fixed_utc.tzinfo is None:
            raise ValueError("fixed_utc must be timezone-aware")
        self._fixed_utc = fixed_utc.astimezone(UTC)
        self._tz = ZoneInfo(timezone_name)

    def now_utc(self) -> datetime:
        """Return the fixed UTC datetime."""
        return self._fixed_utc

    def today_business(self) -> date:
        """Return the fixed business date in the configured timezone."""
        return self._fixed_utc.astimezone(self._tz).date()
