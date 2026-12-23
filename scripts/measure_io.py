"""Time folder scans and SQLite commits: the evidence for ADR-003 and ADR-005.

Uses only a temporary folder. Run: python scripts/measure_io.py
"""

import os
import platform
import sqlite3
import statistics
import tempfile
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path


def measure(label: str, action: Callable[[], object], repeats: int) -> None:
    times_ms = []
    for _ in range(repeats):
        start = time.perf_counter()
        action()
        times_ms.append((time.perf_counter() - start) * 1000)
    print(
        f"{label}: median {statistics.median(times_ms):.2f} ms, "
        f"max {max(times_ms):.2f} ms ({repeats} repeats)"
    )


def scan(folder: Path) -> list[tuple[str, int, int]]:
    """Sizes from the folder listing: on Windows they can be out of date."""
    with os.scandir(folder) as entries:
        return [
            (entry.name, entry.stat().st_size, entry.stat().st_mtime_ns)
            for entry in entries
        ]


def scan_with_stat(folder: Path) -> list[tuple[str, int, int]]:
    """One os.stat per file, as adapters.local_files does (ADR-005)."""
    with os.scandir(folder) as entries:
        facts = [(entry.name, os.stat(entry.path)) for entry in entries]
    return [(name, stat.st_size, stat.st_mtime_ns) for name, stat in facts]


def main() -> None:
    print(f"Python {platform.python_version()}, SQLite {sqlite3.sqlite_version}")
    print(platform.platform())
    for count in (100, 1_000, 10_000):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            for index in range(count):
                (folder / f"{index}.gpx").touch()
            measure(f"scan {count} files", partial(scan, folder), 20)
            measure(f"scan {count} files, os.stat", partial(scan_with_stat, folder), 20)
    with tempfile.TemporaryDirectory() as name:
        connection = sqlite3.connect(Path(name) / "test.db")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = FULL")
        connection.execute("CREATE TABLE runs (id INTEGER PRIMARY KEY, state TEXT)")

        def commit() -> None:
            with connection:
                connection.execute("INSERT INTO runs (state) VALUES ('pending')")

        measure("SQLite insert and commit", commit, 200)
        connection.close()


if __name__ == "__main__":
    main()
