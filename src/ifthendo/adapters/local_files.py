"""Facts about files on this computer."""

import fnmatch
import os
import stat
from pathlib import Path

from ifthendo.application.ports import FolderError
from ifthendo.domain.event import Event, file_event
from ifthendo.domain.folder import FileSeen


def event_for_file(path: Path) -> Event:
    """The event a new file at this path would cause. Raises OSError."""
    full = path.resolve(strict=True)
    if not full.is_file():
        raise FileNotFoundError(2, "is not a file", str(path))
    return file_event(full.name, str(full), full.stat().st_size)


class LocalFolders:
    """Scans folders on a local disk (ADR-005)."""

    def scan(self, folder: str, pattern: str) -> list[FileSeen]:
        base = Path(folder).expanduser()
        try:
            with os.scandir(base) as listing:
                entries = list(listing)
        except OSError as error:
            raise FolderError(f"cannot read {base}: {error.strerror}") from error
        seen: list[FileSeen] = []
        for entry in entries:
            # fnmatch ignores case where the system does: on Windows.
            if not fnmatch.fnmatch(entry.name, pattern):
                continue
            try:
                # Not entry.stat(): on Windows the folder listing can keep an
                # old size while another program is still writing the file.
                facts = os.stat(entry.path)
            except OSError:
                continue  # gone since the listing, or not readable now
            if not stat.S_ISREG(facts.st_mode):
                continue
            full = os.path.abspath(entry.path)
            seen.append(
                FileSeen(
                    key=os.path.normcase(full),
                    path=full,
                    name=entry.name,
                    size=facts.st_size,
                    modified_ns=facts.st_mtime_ns,
                )
            )
        return seen
