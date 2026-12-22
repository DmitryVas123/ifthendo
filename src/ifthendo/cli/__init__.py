"""Command line: argument parsing and output only."""

import argparse
from collections.abc import Sequence

from ifthendo import __version__


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the process exit code."""
    parser = argparse.ArgumentParser(
        prog="ifthendo",
        description="Local-first personal automation: event -> condition -> action.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.parse_args(argv)
    parser.print_help()
    return 0
