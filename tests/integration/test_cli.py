"""The command line starts and reports its version."""

import subprocess
import sys
from pathlib import Path

import pytest

from ifthendo import __version__
from ifthendo.cli import main


def test_without_arguments_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage: ifthendo" in capsys.readouterr().out


def test_module_entry_point_prints_version() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "ifthendo", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == f"ifthendo {__version__}"


GOOD = """
name: good
when: { file_created: { path: ~/hikes } }
do: [ { notify_telegram: { text: "{file.name}" } } ]
"""


def test_validate_exit_codes_and_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    good = tmp_path / "good.yaml"
    good.write_text(GOOD, encoding="utf-8")
    assert main(["validate", str(good)]) == 0
    assert capsys.readouterr().out == f"{good}: ok\n1 checked, 0 with problems\n"

    bad = tmp_path / "bad.yaml"
    text = GOOD.replace("name: good", "name: bad").replace("file.name", "file.nam")
    bad.write_text(text, encoding="utf-8")
    assert main(["validate", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert f"{bad}: do[0].notify_telegram.text: unknown field 'file.nam'" in out
    assert "2 checked, 1 with problems" in out

    assert main(["validate", str(tmp_path / "missing.yaml")]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: cannot read")
