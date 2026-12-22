"""When a file counts as complete: the same in two scans (ADR-005)."""

from ifthendo.domain.folder import FileSeen, settled


def seen(name: str, size: int = 10, modified: int = 1) -> FileSeen:
    return FileSeen(f"/f/{name}", f"/f/{name}", name, size, modified)


def scan(*files: FileSeen) -> dict[str, FileSeen]:
    return {file.key: file for file in files}


def test_a_file_is_settled_when_two_scans_agree() -> None:
    assert settled(scan(seen("a")), [seen("a")]) == [seen("a")]


def test_a_file_seen_once_is_not_settled() -> None:
    assert settled({}, [seen("a")]) == []


def test_a_file_that_grows_or_is_touched_is_not_settled() -> None:
    before = scan(seen("a", size=10), seen("b", modified=1))
    assert settled(before, [seen("a", size=20), seen("b", modified=2)]) == []


def test_a_file_that_disappeared_is_not_reported() -> None:
    assert settled(scan(seen("a"), seen("b")), [seen("b")]) == [seen("b")]


def test_the_event_has_the_file_fields() -> None:
    event = seen("a.gpx", size=42).event()
    assert event.type == "file_created"
    assert event.fields == {
        "file.name": "a.gpx",
        "file.path": "/f/a.gpx",
        "file.size": 42,
    }
