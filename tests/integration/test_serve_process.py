"""`ifthendo serve` as a real process, stopped the way a person stops it.

On Windows the test sends Ctrl+Break to a new process group (Ctrl+C cannot be
sent to one); elsewhere SIGINT, which is what Ctrl+C sends.
"""

import signal
import subprocess
import sys
import time
from pathlib import Path

from ifthendo.adapters.sqlite import SqliteRunStore
from ifthendo.domain.run import Run, RunState

# The real command, with an action that only waits: nothing leaves the computer.
CHILD = """
import asyncio, sys
from ifthendo import bootstrap
from ifthendo.cli import main

class Slow:
    secrets = frozenset()
    async def execute(self, params):
        print("in action", flush=True)
        await asyncio.sleep(float(sys.argv[1]))
        print("action done", flush=True)

bootstrap.executors = lambda settings: {"http_request": Slow()}
sys.exit(main(["serve", "s.yaml"]))
"""

SCENARIO = """
name: tick
when: {{ schedule: {{ every: 1h, catch_up: {catch_up} }} }}
do:
  - http_request: {{ url: "http://localhost:9/never" }}
"""


def start(
    folder: Path, action_seconds: float, catch_up: bool, scenario: str | None = None
) -> subprocess.Popen[str]:
    text = SCENARIO.format(catch_up=str(catch_up).lower())
    (folder / "s.yaml").write_text(scenario or text, encoding="utf-8")
    flags = 0
    if sys.platform == "win32":  # an if statement: mypy checks other systems too
        flags = subprocess.CREATE_NEW_PROCESS_GROUP
    return subprocess.Popen(
        [sys.executable, "-c", CHILD, str(action_seconds)],
        cwd=folder,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        creationflags=flags,
    )


def press_ctrl_c(process: subprocess.Popen[str]) -> None:
    if sys.platform == "win32":
        process.send_signal(signal.CTRL_BREAK_EVENT)
    else:
        process.send_signal(signal.SIGINT)


def wait_for_line(process: subprocess.Popen[str], expected: str) -> None:
    assert process.stdout is not None
    for line in process.stdout:
        if line.strip() == expected:
            return
    raise AssertionError(f"the process ended before printing {expected!r}")


def wait_for_log(process: subprocess.Popen[str], ending: str) -> None:
    assert process.stderr is not None
    for line in process.stderr:
        if line.rstrip().endswith(ending):
            return
    raise AssertionError(f"the process ended before logging {ending!r}")


def finish(process: subprocess.Popen[str]) -> tuple[str, str]:
    try:
        return process.communicate(timeout=20)
    finally:
        process.kill()


def ifthendo_stop(folder: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ifthendo", "stop"],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=70,
        check=False,
    )


def runs(folder: Path) -> list[Run]:
    store = SqliteRunStore(folder / "data" / "ifthendo.db")
    try:
        return list(store.recent(10))
    finally:
        store.close()


def test_stop_during_a_run_keeps_its_result(tmp_path: Path) -> None:
    process = start(tmp_path, action_seconds=1.5, catch_up=True)
    wait_for_line(process, "in action")
    press_ctrl_c(process)
    out, err = finish(process)
    assert process.returncode == 0, err
    assert "action done" in out and "stopped" in out
    assert "stopping after the current run" in err
    (run,) = runs(tmp_path)
    assert (run.state, run.actions_done) == (RunState.SUCCEEDED, 1)


def test_a_second_ctrl_c_stops_at_once(tmp_path: Path) -> None:
    process = start(tmp_path, action_seconds=60, catch_up=True)
    wait_for_line(process, "in action")
    press_ctrl_c(process)
    time.sleep(0.5)
    press_ctrl_c(process)
    out, err = finish(process)
    assert process.returncode == 130, err
    assert "action done" not in out
    (run,) = runs(tmp_path)
    assert (run.state, run.actions_done) == (RunState.INTERRUPTED, 0)


def test_stop_while_waiting_ends_without_a_run(tmp_path: Path) -> None:
    process = start(tmp_path, action_seconds=0, catch_up=False)
    assert process.stdout is not None
    assert process.stdout.readline().startswith("serving 1 scheduled and 0 folder")
    began = time.monotonic()
    press_ctrl_c(process)
    out, err = finish(process)
    assert process.returncode == 0, err
    assert time.monotonic() - began < 10
    assert "stopped" in out
    assert runs(tmp_path) == []


def test_a_file_that_arrived_while_the_service_was_off_runs_once(
    tmp_path: Path,
) -> None:
    hikes = tmp_path / "hikes"
    hikes.mkdir()
    watch = (
        "name: new-track\n"
        f"when: {{ file_created: {{ path: '{hikes}', pattern: '*.gpx' }} }}\n"
        "do:\n"
        '  - http_request: { url: "http://localhost:9/never" }\n'
    )
    first = start(tmp_path, 0, False, watch)
    wait_for_log(first, "new-track: first scan, 0 files recorded as known")
    press_ctrl_c(first)
    _, err = finish(first)
    assert first.returncode == 0, err

    (hikes / "a.gpx").write_text("track", encoding="utf-8")
    second = start(tmp_path, 0, False, watch)
    wait_for_line(second, "action done")  # after two scans, 5 s apart
    press_ctrl_c(second)
    _, err = finish(second)
    assert second.returncode == 0, err
    (run,) = runs(tmp_path)
    assert run.state is RunState.SUCCEEDED
    assert run.event.fields["file.name"] == "a.gpx"


def test_ifthendo_stop_lets_the_current_run_finish(tmp_path: Path) -> None:
    process = start(tmp_path, action_seconds=2, catch_up=True)
    wait_for_line(process, "in action")
    stopping = ifthendo_stop(tmp_path)
    assert stopping.returncode == 0, stopping.stderr
    assert stopping.stdout.splitlines()[-1] == "stopped"
    out, err = finish(process)
    assert process.returncode == 0, err
    assert "action done" in out
    assert "stop requested" in err
    (run,) = runs(tmp_path)
    assert (run.state, run.actions_done) == (RunState.SUCCEEDED, 1)


def test_a_stop_request_from_before_the_start_is_ignored(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "ifthendo.stop").touch()
    process = start(tmp_path, action_seconds=0, catch_up=False)
    assert process.stdout is not None
    assert process.stdout.readline().startswith("serving")
    time.sleep(2)  # two checks for a request
    assert process.poll() is None
    stopping = ifthendo_stop(tmp_path)
    assert stopping.returncode == 0, stopping.stderr
    _, err = finish(process)
    assert process.returncode == 0, err
