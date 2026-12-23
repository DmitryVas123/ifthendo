"""Scanning a real folder, including a file that another process still writes."""

import itertools
import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from fakes import FakeFolders
from ifthendo.adapters.local_files import LocalFolders
from ifthendo.application.ports import FolderError, Folders
from ifthendo.domain.folder import FileSeen, settled


def names(files: list[FileSeen]) -> list[str]:
    return sorted(file.name for file in files)


def test_lists_matching_files_with_size_and_key(tmp_path: Path) -> None:
    (tmp_path / "a.gpx").write_bytes(b"12345")
    (tmp_path / "B.GPX").write_bytes(b"1")
    (tmp_path / "notes.txt").write_bytes(b"x")
    (tmp_path / "sub.gpx").mkdir()  # a folder is not a file
    (tmp_path / "sub.gpx" / "inner.gpx").write_bytes(b"x")  # nor are subfolders read
    files = LocalFolders().scan(str(tmp_path), "*.gpx")
    expected = ["B.GPX", "a.gpx"] if sys.platform == "win32" else ["a.gpx"]
    assert names(files) == expected
    a = next(file for file in files if file.name == "a.gpx")
    assert a.path == str(tmp_path / "a.gpx")
    assert a.key == os.path.normcase(a.path)
    assert a.size == 5
    assert a.modified_ns == (tmp_path / "a.gpx").stat().st_mtime_ns


@pytest.mark.skipif(sys.platform != "win32", reason="Windows ignores case")
def test_the_key_ignores_case_on_windows(tmp_path: Path) -> None:
    (tmp_path / "Track.GPX").write_bytes(b"x")
    (file,) = LocalFolders().scan(str(tmp_path).upper(), "*")
    assert file.key == str(tmp_path / "track.gpx").lower()


def test_a_folder_in_home_can_be_written_with_a_tilde(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    (tmp_path / "hikes").mkdir()
    (tmp_path / "hikes" / "a.gpx").write_bytes(b"x")
    assert names(LocalFolders().scan("~/hikes", "*")) == ["a.gpx"]


# The fake must keep the same promises as the real adapter.
@pytest.fixture(params=["local", "fake"])
def folders(request: pytest.FixtureRequest, tmp_path: Path) -> tuple[Folders, str]:
    (tmp_path / "a.gpx").write_bytes(b"1")
    (tmp_path / "b.txt").write_bytes(b"1")
    if request.param == "local":
        return LocalFolders(), str(tmp_path)
    fake = FakeFolders()
    fake.files["/hikes"] = [
        FileSeen(f"/hikes/{name}", f"/hikes/{name}", name, 1, 1)
        for name in ("a.gpx", "b.txt")
    ]
    return fake, "/hikes"


def test_folders_filter_by_pattern(folders: tuple[Folders, str]) -> None:
    scanner, folder = folders
    assert [file.name for file in scanner.scan(folder, "*.gpx")] == ["a.gpx"]
    assert len(scanner.scan(folder, "*")) == 2


def test_a_missing_folder_raises(folders: tuple[Folders, str]) -> None:
    scanner, folder = folders
    with pytest.raises(FolderError, match="cannot read"):
        scanner.scan(folder + "-missing", "*")


# Writes in pieces without flushing, like a download; prints once it began.
WRITER = """
import sys, time
with open(sys.argv[1], "wb", buffering=0) as out:
    out.write(b"x" * 1000)
    print("started", flush=True)
    for _ in range(int(sys.argv[2])):
        time.sleep(0.1)
        out.write(b"x" * 100_000)
"""


def scans_while(
    condition: Callable[[], bool], folder: Path, interval: float
) -> list[dict[str, FileSeen]]:
    results = []
    while condition():
        results.append({f.key: f for f in LocalFolders().scan(str(folder), "*")})
        time.sleep(interval)
    return results


def test_a_file_another_process_still_writes_is_never_settled(tmp_path: Path) -> None:
    target = tmp_path / "download.bin"
    writer = subprocess.Popen(
        [sys.executable, "-c", WRITER, str(target), "25"],
        stdout=subprocess.PIPE,
        text=True,
    )
    assert writer.stdout is not None
    assert writer.stdout.readline().strip() == "started"
    during = scans_while(lambda: writer.poll() is None, tmp_path, 0.35)
    writer.wait()
    assert len(during) >= 3
    for before, after in itertools.pairwise(during):
        assert settled(before, after.values()) == []
    first = {f.key: f for f in LocalFolders().scan(str(tmp_path), "*")}
    (done,) = settled(first, LocalFolders().scan(str(tmp_path), "*"))
    assert done.size == 1000 + 25 * 100_000
