"""Every test runs without the network, real secrets, and real data."""

import os
from pathlib import Path

import httpx
import pytest


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def refuse(*_: object) -> httpx.Response:
        raise AssertionError("a test tried to use the network")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refuse)
    for name in list(os.environ):
        if name.startswith("IFTHENDO_"):
            monkeypatch.delenv(name)
    folder = tmp_path / "cwd"
    folder.mkdir()
    monkeypatch.chdir(folder)  # .env and data/ are looked up in this folder
