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


def start(folder: Path, action_seconds: float, catch_up: bool) -> subprocess.Popen[str]:
    text = SCENARIO.format(catch_up=str(catch_up).lower())
    (folder / "s.yaml").write_text(text, encoding="utf-8")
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


def finish(process: subprocess.Popen[str]) -> tuple[str, str]:
    try:
        return process.communicate(timeout=20)
    finally:
        process.kill()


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
    assert process.stdout.readline().startswith("serving 1 scheduled of 1")
    began = time.monotonic()
    press_ctrl_c(process)
    out, err = finish(process)
    assert process.returncode == 0, err
    assert time.monotonic() - began < 10
    assert "stopped" in out
    assert runs(tmp_path) == []
