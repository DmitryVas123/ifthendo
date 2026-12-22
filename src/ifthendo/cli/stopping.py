"""Ctrl+C and Ctrl+Break for ``serve``: the first stops in order, the second at once.

A kill from outside (Task Manager, Task Scheduler's "End", a shutdown) gives
the process no chance to react; its run is then ``interrupted`` (ADR-006).
"""

import asyncio
import signal
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from types import FrameType

# SIGBREAK is Ctrl+Break, and exists only on Windows. SIGTERM comes from other
# programs on Linux; on Windows nothing sends it. An if statement, because
# mypy understands sys.platform only there.
SIGNALS: tuple[signal.Signals, ...]
if sys.platform == "win32":
    SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGBREAK)
else:
    SIGNALS = (signal.SIGINT, signal.SIGTERM)


@contextmanager
def stop_on_signals(stop: asyncio.Event, task: asyncio.Task[object]) -> Iterator[None]:
    """While inside, the first signal sets ``stop`` and the second cancels ``task``."""
    loop = asyncio.get_running_loop()

    def first() -> None:
        stop.set()
        print(
            "stopping after the current run; press Ctrl+C again to stop now",
            file=sys.stderr,
        )

    # The handler runs between two bytecodes, so it only schedules the work.
    def handle(_signum: int, _frame: FrameType | None) -> None:
        loop.call_soon_threadsafe(task.cancel if stop.is_set() else first)

    previous = {number: signal.signal(number, handle) for number in SIGNALS}
    try:
        yield
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
