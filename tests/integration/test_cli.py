"""The commands as a person uses them. Only the HTTP transport is fake."""

import subprocess
import sys
import threading
from collections.abc import Mapping
from pathlib import Path

import httpx
import pytest

from ifthendo import __version__, bootstrap
from ifthendo.adapters.http_actions import HttpRequestExecutor, TelegramExecutor
from ifthendo.adapters.sqlite import exclusive_lock
from ifthendo.application.ports import ActionExecutor
from ifthendo.bootstrap import Settings
from ifthendo.cli import main

BOT = "123456:AAbot-token"
KEY = "Bearer s3cret-value"
ENV = f"IFTHENDO_TELEGRAM_BOT_TOKEN={BOT}\nIFTHENDO_TELEGRAM_CHAT_ID=42\nMY_KEY={KEY}\n"
SCENARIO = """
name: new-track
when: { file_created: { path: ~/hikes } }
if: [ { field: file.size, op: gt, value: 3 } ]
do:
  - http_request:
      url: https://example.org/hook
      method: POST
      headers: { Authorization: { secret: MY_KEY } }
      json: { file: "{file.name}" }
  - notify_telegram: { text: "New: {file.name}" }
"""


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Request]:
    """Requests that would have been sent. Telegram fails for "broken" files."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.host == "api.telegram.org" and b"broken" in request.content:
            return httpx.Response(401, json={"description": "Unauthorized"})
        return httpx.Response(200, json={"ok": True})

    def fake(settings: Settings) -> Mapping[str, ActionExecutor]:
        transport = httpx.MockTransport(handler)
        return {
            "http_request": HttpRequestExecutor(settings.secrets, transport),
            "notify_telegram": TelegramExecutor(settings.secrets, transport),
        }

    monkeypatch.setattr(bootstrap, "executors", fake)
    return requests


@pytest.fixture
def scenario() -> str:
    """The current folder is an empty temporary one (conftest.py)."""
    Path(".env").write_text(ENV, encoding="utf-8")
    Path("a.gpx").write_text("12345", encoding="utf-8")
    Path("broken.gpx").write_text("12345", encoding="utf-8")
    Path("s.yaml").write_text(SCENARIO, encoding="utf-8")
    return "s.yaml"


def test_without_arguments_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage: ifthendo" in capsys.readouterr().out


def test_module_entry_point_prints_version() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "ifthendo", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == f"ifthendo {__version__}"


def test_validate(scenario: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", scenario]) == 0
    assert capsys.readouterr().out == "s.yaml: ok\n1 checked, 0 with problems\n"

    text = SCENARIO.replace("new-track", "bad").replace("{file.name}", "{file.nam}")
    Path("bad.yaml").write_text(text, encoding="utf-8")
    assert main(["validate", "."]) == 1
    out = capsys.readouterr().out
    assert "bad.yaml: do[1].notify_telegram.text: unknown field 'file.nam'" in out
    assert "2 checked, 1 with problems" in out

    assert main(["validate", "missing.yaml"]) == 2
    assert capsys.readouterr().err.startswith("error: cannot read")


def test_validate_reports_missing_secrets(
    scenario: str, capsys: pytest.CaptureFixture[str]
) -> None:
    Path(".env").unlink()
    assert main(["validate", scenario]) == 1
    out = capsys.readouterr().out
    assert "headers.Authorization: secret MY_KEY is not set" in out
    assert "secret IFTHENDO_TELEGRAM_BOT_TOKEN is not set" in out


def test_run_and_history(
    scenario: str, sent: list[httpx.Request], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["run", scenario, "--file", "a.gpx"]) == 0
    assert "state: succeeded" in capsys.readouterr().out
    assert [request.url.host for request in sent] == ["example.org", "api.telegram.org"]

    assert main(["run", scenario, "--file", "broken.gpx"]) == 1
    capsys.readouterr()

    assert main(["runs"]) == 0
    _, newest, oldest = capsys.readouterr().out.splitlines()
    assert newest.endswith("1/2  new-track: Telegram: Unauthorized")
    assert "succeeded" in oldest

    assert main(["runs", "2"]) == 0
    out = capsys.readouterr().out
    assert "file.name: broken.gpx" in out
    assert "do[0] http_request: done" in out
    assert "do[1] notify_telegram: failed" in out

    assert main(["runs", "3"]) == 2


def test_no_secret_is_stored_or_printed(
    scenario: str, sent: list[httpx.Request], capsys: pytest.CaptureFixture[str]
) -> None:
    for file in ("a.gpx", "broken.gpx"):
        main(["run", scenario, "--file", file])
        main(["run", scenario, "--file", file, "--dry-run"])
    main(["runs"])
    main(["runs", "1"])
    captured = capsys.readouterr()
    stored = b"".join(path.read_bytes() for path in Path("data").iterdir())
    assert b"new-track" in stored
    for secret in (BOT, KEY, "s3cret-value"):
        assert secret not in captured.out + captured.err
        assert secret.encode() not in stored


def test_dry_run_sends_and_stores_nothing(
    scenario: str, sent: list[httpx.Request], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["run", scenario, "--file", "a.gpx", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "headers.Authorization: <secret MY_KEY>" in out
    assert "text: New: a.gpx" in out
    assert sent == []
    assert not Path("data").exists()


def test_conditions_can_prevent_a_run(
    scenario: str, sent: list[httpx.Request], capsys: pytest.CaptureFixture[str]
) -> None:
    Path("a.gpx").write_text("1", encoding="utf-8")
    assert main(["run", scenario, "--file", "a.gpx"]) == 0
    assert "conditions do not hold" in capsys.readouterr().out
    assert sent == []


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["run", "s.yaml"], "add --file PATH"),
        (["run", "s.yaml", "--file", "none.gpx"], "cannot read none.gpx"),
        (["run", "s.yaml", "--file", "."], "is not a file"),
        (["run", "."], "one scenario file, not a folder"),
        (["run", "timer.yaml", "--file", "a.gpx"], "does not fit a schedule"),
    ],
)
def test_wrong_use(
    scenario: str,
    sent: list[httpx.Request],
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
    message: str,
) -> None:
    timer = SCENARIO.replace("file_created: { path: ~/hikes }", "schedule: {every: 1h}")
    timer = timer.replace("file.name", "schedule.due").replace("if: [", "# [")
    Path("timer.yaml").write_text(timer, encoding="utf-8")
    assert main(arguments) == 2
    assert message in capsys.readouterr().err


def test_only_one_process_runs_scenarios(
    scenario: str, sent: list[httpx.Request], capsys: pytest.CaptureFixture[str]
) -> None:
    Path("data").mkdir()
    with exclusive_lock(Path("data") / bootstrap.LOCK) as acquired:
        assert acquired
        assert main(["run", scenario, "--file", "a.gpx"]) == 2
        assert main(["serve", scenario]) == 2
    err = capsys.readouterr().err
    assert err.count("another ifthendo is running scenarios right now") == 2
    assert "perhaps ifthendo serve" in err
    assert sent == []


def test_serve_starts_nothing_while_a_file_has_problems(
    scenario: str, capsys: pytest.CaptureFixture[str]
) -> None:
    Path("bad.yaml").write_text("name: Bad\n", encoding="utf-8")
    assert main(["serve", "."]) == 1
    out = capsys.readouterr().out
    assert "bad.yaml" in out
    assert "nothing was started: fix the problems first" in out
    assert not Path("data").exists()


def test_history_before_the_first_run(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["runs"]) == 0
    assert "no runs yet in" in capsys.readouterr().out
    assert not Path("data").exists()


def test_stop_when_nothing_runs(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["stop"]) == 0
    assert "no ifthendo serve is running" in capsys.readouterr().out
    assert not Path("data", bootstrap.STOP_REQUEST).exists()


def hold_lock(seconds: float) -> threading.Thread:
    """Another process's lock, released after ``seconds``."""
    Path("data").mkdir(exist_ok=True)
    held = threading.Event()

    def hold() -> None:
        with exclusive_lock(Path("data") / bootstrap.LOCK) as acquired:
            assert acquired
            held.set()
            threading.Event().wait(seconds)

    thread = threading.Thread(target=hold)
    thread.start()
    held.wait(5)
    return thread


def test_stop_waits_until_the_lock_is_free(
    capsys: pytest.CaptureFixture[str],
) -> None:
    thread = hold_lock(1)
    assert main(["stop"]) == 0
    thread.join()
    assert "stopped" in capsys.readouterr().out.splitlines()[-1]
    # Nobody took the request (it was not serve); stop removed it.
    assert not Path("data", bootstrap.STOP_REQUEST).exists()


def test_stop_gives_up_after_a_while(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ifthendo.cli.STOP_WAIT_SECONDS", 0.5)
    thread = hold_lock(3)
    try:
        assert main(["stop"]) == 1
        assert "still running" in capsys.readouterr().out
        # The request stays: the service takes it after the current run.
        assert Path("data", bootstrap.STOP_REQUEST).exists()
    finally:
        thread.join()
