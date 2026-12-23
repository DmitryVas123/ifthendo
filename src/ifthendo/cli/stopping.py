"""How ``serve`` is asked to stop.

Ctrl+C and Ctrl+Break: the first stops in order, the second at once. A stop
request from ``ifthendo stop`` (ADR-014) stops in order, like the first.

A kill from outside (Task Manager, Task Scheduler's "End", a shutdown) gives
the process no chance to react; its run is then ``interrupted`` (ADR-006).
"""

import asyncio
import signal
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from types import FrameType

# SIGBREAK is Ctrl+Break, and exists only on Windows. SIGTERM comes from other
# programs on Linux; on Windows nothing sends it. An if statement, because
# mypy understands sys.platform only there.
SIGNALS: tuple[signal.Signals, ...]
if sys.platform == "win32":
    SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGBREAK)
else:
    SIGNALS = (signal.SIGINT, signal.SIGTERM)


REQUEST_CHECK_SECONDS = 1.0


async def stop_on_request(
    stop: asyncio.Event,
    requested: Callable[[], bool],
    every: float = REQUEST_CHECK_SECONDS,
) -> None:
    """Set ``stop`` when ``requested()`` says so; end when ``stop`` is set."""
    while not stop.is_set():
        if requested():
            stop.set()
            print(
                "stop requested; stopping after the current run",
                file=sys.stderr,
                flush=True,
            )
            return
        with suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), every)


@contextmanager
def stop_on_signals(stop: asyncio.Event, task: asyncio.Task[object]) -> Iterator[None]:
    """While inside, the first signal sets ``stop`` and the second cancels ``task``."""
    loop = asyncio.get_running_loop()

    def on_signal() -> None:
        if stop.is_set():
            task.cancel()
            return
        stop.set()
        print(
            "stopping after the current run; press Ctrl+C again to stop now",
            file=sys.stderr,
        )

    if sys.platform == "win32":
        # Windows has no loop.add_signal_handler. Its loop wakes up for a
        # signal by itself; the handler runs between two bytecodes and only
        # hands the work to the loop.
        def handle(_signum: int, _frame: FrameType | None) -> None:
            loop.call_soon_threadsafe(on_signal)

        previous = {number: signal.signal(number, handle) for number in SIGNALS}
        try:
            yield
        finally:
            for number, handler in previous.items():
                signal.signal(number, handler)
    else:
        # With plain signal.signal, a signal can wait unseen until the loop
        # wakes for another reason (seen on Linux: a second Ctrl+C ignored for
        # a minute). add_signal_handler makes the signal wake the loop.
        for number in SIGNALS:
            loop.add_signal_handler(number, on_signal)
        try:
            yield
        finally:
            for number in SIGNALS:
                loop.remove_signal_handler(number)
