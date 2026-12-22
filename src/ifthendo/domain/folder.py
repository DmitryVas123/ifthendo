"""Files seen in a folder, and when one is complete (ADR-005, ADR-014)."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from ifthendo.domain.event import Event, file_event


@dataclass(frozen=True)
class FileSeen:
    """One file in one scan of a folder."""

    # The full path in the form the system compares, such as lower case on
    # Windows. Also the event key (ADR-014).
    key: str
    path: str
    name: str
    size: int
    modified_ns: int

    def event(self) -> Event:
        return file_event(self.name, self.path, self.size)


def settled(
    previous: Mapping[str, FileSeen], current: Iterable[FileSeen]
) -> list[FileSeen]:
    """Files whose size and modification time equal those of the previous scan.

    A file still being written changes between two scans, unless its writer
    pauses for longer than the time between them (ADR-005).
    """
    return [
        seen
        for seen in current
        if (before := previous.get(seen.key)) is not None
        and (before.size, before.modified_ns) == (seen.size, seen.modified_ns)
    ]
