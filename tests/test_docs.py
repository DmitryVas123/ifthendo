"""Documents link to each other instead of repeating facts, so links must work."""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
DOCUMENTS = sorted([*REPO.glob("*.md"), *(REPO / "docs").rglob("*.md")])
RECORDS = sorted((REPO / "docs" / "adr").glob("[0-9]*.md"))
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")


@pytest.mark.parametrize("path", DOCUMENTS, ids=lambda p: p.name)
def test_relative_links_point_to_existing_files(path: Path) -> None:
    for target in LINK.findall(path.read_text(encoding="utf-8")):
        if "://" not in target:
            assert (path.parent / target).exists(), f"{path.name}: {target}"


@pytest.mark.parametrize("path", RECORDS, ids=lambda p: p.name)
def test_decision_record_is_indexed_and_complete(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    index = (path.parent / "README.md").read_text(encoding="utf-8")
    assert f"]({path.name})" in index
    assert text.startswith(f"# ADR-{path.name[:3]}: ")
    for field in ("Status", "Date", "Phase"):
        assert f"**{field}:**" in text
    headings = re.findall(r"^## (.+)$", text, flags=re.MULTILINE)
    assert headings == ["Context", "Decision", "Evidence", "Consequences"]
