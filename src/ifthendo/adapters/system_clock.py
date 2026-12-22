"""The real clock, in the computer's time zone (ADR-013)."""

import asyncio
from datetime import datetime, tzinfo

import tzlocal


class SystemClock:
    def __init__(self) -> None:
        # Read once: a change of the computer's zone counts from the next start.
        self._zone: tzinfo = tzlocal.get_localzone()

    def now(self) -> datetime:
        return datetime.now(self._zone)

    def zone(self) -> tzinfo:
        return self._zone

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)
