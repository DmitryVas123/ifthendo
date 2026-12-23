"""The stop-request watcher of ``serve`` (ADR-014)."""

import asyncio

import pytest

from ifthendo.cli.stopping import stop_on_request


def test_a_request_sets_stop(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO")
    stop = asyncio.Event()
    answers = iter([False, False, True])
    asyncio.run(asyncio.wait_for(stop_on_request(stop, lambda: next(answers), 0.01), 5))
    assert stop.is_set()
    assert "stop requested" in caplog.text


def test_ends_without_a_request_once_stop_is_set() -> None:
    asked: list[bool] = []

    def requested() -> bool:
        asked.append(True)
        return False

    async def scenario() -> None:
        stop = asyncio.Event()
        watcher = asyncio.create_task(stop_on_request(stop, requested, 60))
        await asyncio.sleep(0)
        stop.set()  # for example by Ctrl+C
        await asyncio.wait_for(watcher, 5)  # does not wait the 60 s

    asyncio.run(scenario())
    assert asked == [True]
