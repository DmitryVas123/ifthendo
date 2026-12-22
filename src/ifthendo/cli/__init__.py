"""Command line: argument parsing and output only."""

import argparse
import sys
from collections.abc import Sequence
from io import TextIOWrapper
from pathlib import Path

from ifthendo import __version__, bootstrap
from ifthendo.application.ports import ScenarioSourceError
from ifthendo.application.validate import validate_scenarios

EXIT_OK = 0
EXIT_INVALID = 1  # a scenario has problems
EXIT_USAGE = 2  # wrong arguments or unreadable path (argparse uses 2 as well)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the process exit code."""
    # A redirected Windows console may not know every letter of a file name.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return _validate(args.path)
    parser.print_help()
    return EXIT_OK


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
    return parser


def _validate(path: Path) -> int:
    try:
        results = validate_scenarios(bootstrap.scenario_source(path))
    except ScenarioSourceError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_USAGE
    for result in results:
        if not result.problems:
            print(f"{result.file}: ok")
        for problem in result.problems:
            print(f"{result.file}: {problem.where}: {problem.message}")
    invalid = sum(1 for result in results if result.problems)
    print(f"{len(results)} checked, {invalid} with problems")
    return EXIT_INVALID if invalid else EXIT_OK
