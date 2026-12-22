"""Facts about files on this computer."""

from pathlib import Path

from ifthendo.domain.event import Event, file_event


def event_for_file(path: Path) -> Event:
    """The event a new file at this path would cause. Raises OSError."""
    full = path.resolve(strict=True)
    if not full.is_file():
        raise FileNotFoundError(2, "is not a file", str(path))
    return file_event(full.name, str(full), full.stat().st_size)
