"""Command line: argument parsing and output only."""

import argparse
import asyncio
import logging
import sys
import time
from collections.abc import Iterable, Mapping, Sequence
from io import TextIOWrapper
from pathlib import Path

from ifthendo import __version__, bootstrap
from ifthendo.application.execute import run_scenario
from ifthendo.application.ports import (
    ActionExecutor,
    RunStore,
    RunStoreError,
    ScenarioSourceError,
)
from ifthendo.application.serve import serve
from ifthendo.application.validate import validate_scenarios
from ifthendo.bootstrap import Settings, SettingsError
from ifthendo.cli import output
from ifthendo.cli.stopping import stop_on_request, stop_on_signals
from ifthendo.domain.event import Event, schedule_event
from ifthendo.domain.run import RunState
from ifthendo.domain.scenario import Scenario

EXIT_OK = 0
EXIT_PROBLEM = 1  # a scenario has problems, or a run failed
EXIT_USAGE = 2  # wrong arguments or unreadable path (argparse uses 2 as well)
EXIT_INTERRUPTED = 130  # Ctrl+C

STOP_WAIT_SECONDS = 60.0  # how long ``stop`` waits for the service (ADR-014)


class _UsageError(Exception):
    pass


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the process exit code."""
    # A redirected Windows console may not know every letter of a file name.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return EXIT_OK
    try:
        settings = bootstrap.load_settings(Path.cwd())
        if args.command == "validate":
            return _validate(settings, args.path)
        if args.command == "run":
            return _run(settings, args.path, args.file, args.dry_run)
        if args.command == "serve":
            return _serve(settings, args.path)
        if args.command == "stop":
            return _stop(settings)
        return _runs(settings, args.id, args.limit)
    except (ScenarioSourceError, RunStoreError, SettingsError, _UsageError) as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return EXIT_INTERRUPTED


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ifthendo",
        description="Local-first personal automation: event -> condition -> action.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command", title="commands")

    validate = commands.add_parser(
        "validate", help="check scenario files without running them"
    )
    validate.add_argument("path", type=Path, help="a scenario file or a folder of them")

    run = commands.add_parser("run", help="run one scenario now")
    run.add_argument("path", type=Path, help="a scenario file")
    run.add_argument(
        "--file", type=Path, help="the file that a file_created scenario should see"
    )
    run.add_argument(
        "--dry-run", action="store_true", help="show the actions, send nothing"
    )

    serve_ = commands.add_parser(
        "serve", help="run schedule and folder scenarios until stopped"
    )
    serve_.add_argument("path", type=Path, help="a scenario file or a folder of them")

    commands.add_parser(
        "stop", help="ask a running serve to stop after the current run"
    )

    runs = commands.add_parser("runs", help="show the run history")
    runs.add_argument("id", type=int, nargs="?", help="show one run in detail")
    runs.add_argument("--limit", type=_positive, default=20, help="default: 20")
    return parser


def _positive(text: str) -> int:
    number = int(text)
    if number < 1:
        raise ValueError
    return number


def _print(lines: Iterable[str]) -> None:
    for line in lines:
        print(line)


def _validate(settings: Settings, path: Path) -> int:
    results = validate_scenarios(
        bootstrap.scenario_source(path), bootstrap.executors(settings), settings.secrets
    )
    _print(f"{result.file}: ok" for result in results if not result.problems)
    _print(output.problem_lines(results))
    invalid = sum(1 for result in results if result.problems)
    print(f"{len(results)} checked, {invalid} with problems")
    return EXIT_PROBLEM if invalid else EXIT_OK


def _run(settings: Settings, path: Path, file: Path | None, dry_run: bool) -> int:
    if path.is_dir():
        raise _UsageError("run needs one scenario file, not a folder")
    executors = bootstrap.executors(settings)
    results = validate_scenarios(
        bootstrap.scenario_source(path), executors, settings.secrets
    )
    scenario = results[0].scenario
    if scenario is None or results[0].problems:
        _print(output.problem_lines(results))
        return EXIT_PROBLEM
    event = _event(scenario, file)
    if not scenario.accepts(event):
        print("the conditions do not hold for this event; nothing to do")
        return EXIT_OK
    if dry_run:
        _print(output.dry_run_lines(scenario, event))
        return EXIT_OK
    with bootstrap.open_store(settings) as store:
        run = asyncio.run(
            run_scenario(scenario, event, store, executors, bootstrap.clock())
        )
    if run is None:
        return EXIT_OK
    _print(output.run_details(run))
    return EXIT_OK if run.state is RunState.SUCCEEDED else EXIT_PROBLEM


def _serve(settings: Settings, path: Path) -> int:
    executors = bootstrap.executors(settings)
    results = validate_scenarios(
        bootstrap.scenario_source(path), executors, settings.secrets
    )
    scenarios = [result.scenario for result in results if result.scenario]
    if len(scenarios) < len(results) or any(result.problems for result in results):
        _print(output.problem_lines(results))
        print("nothing was started: fix the problems first")
        return EXIT_PROBLEM
    _log_to_stderr()
    with bootstrap.open_store(settings) as store:
        # A request from before this start is not meant for this service.
        bootstrap.take_stop_request(settings)
        try:
            asyncio.run(_serve_until_stopped(settings, scenarios, store, executors))
        except asyncio.CancelledError:
            print("stopped at once; a cut-off run is interrupted", file=sys.stderr)
            return EXIT_INTERRUPTED
    print("stopped")
    return EXIT_OK


async def _serve_until_stopped(
    settings: Settings,
    scenarios: Sequence[Scenario],
    store: RunStore,
    executors: Mapping[str, ActionExecutor],
) -> None:
    stop = asyncio.Event()
    task = asyncio.current_task()
    assert task is not None  # noqa: S101 - inside asyncio.run
    with stop_on_signals(stop, task):
        # Only now does Ctrl+C stop in order; before, it ends the process.
        scheduled = sum(s.trigger.type == "schedule" for s in scenarios)
        watched = sum(s.trigger.type == "file_created" for s in scenarios)
        print(
            f"serving {scheduled} scheduled and {watched} folder scenarios; "
            "Ctrl+C or ifthendo stop stops after the current run",
            flush=True,
        )
        watcher = asyncio.create_task(
            stop_on_request(stop, lambda: bootstrap.take_stop_request(settings))
        )
        try:
            await serve(
                scenarios,
                store,
                executors,
                bootstrap.clock(),
                stop,
                bootstrap.folders(),
            )
        finally:
            watcher.cancel()


def _stop(settings: Settings) -> int:
    if not bootstrap.request_stop(settings):
        print("no ifthendo serve is running")
        return EXIT_OK
    print("asked ifthendo serve to stop after the current run; waiting", flush=True)
    deadline = time.monotonic() + STOP_WAIT_SECONDS
    while time.monotonic() < deadline:
        time.sleep(0.25)
        if not bootstrap.service_running(settings):
            # Still there if the lock was held by ``run``, which does not read it.
            bootstrap.take_stop_request(settings)
            print("stopped")
            return EXIT_OK
    print(
        f"still running after {STOP_WAIT_SECONDS:.0f} seconds; "
        "it stops when the current run ends"
    )
    return EXIT_PROBLEM


def _log_to_stderr() -> None:
    """Our own messages only: other libraries may log addresses with secrets."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger = logging.getLogger("ifthendo")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def _event(scenario: Scenario, file: Path | None) -> Event:
    if scenario.trigger.type == "schedule":
        if file is not None:
            raise _UsageError("--file does not fit a schedule scenario")
        return schedule_event(bootstrap.clock().now())
    if file is None:
        raise _UsageError("this scenario waits for a file: add --file PATH")
    try:
        return bootstrap.file_event(file)
    except OSError as error:
        raise _UsageError(f"cannot read {file}: {error.strerror}") from error


def _runs(settings: Settings, run_id: int | None, limit: int) -> int:
    with bootstrap.open_history(settings) as store:
        if store is None:
            print(f"no runs yet in {settings.data_dir}")
            return EXIT_OK
        if run_id is None:
            _print(output.run_lines(store.recent(limit)))
            return EXIT_OK
        run = store.get(run_id)
        if run is None:
            raise _UsageError(f"there is no run {run_id}")
        _print(output.run_details(run))
        return EXIT_OK
