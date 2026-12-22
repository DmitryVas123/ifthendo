from pathlib import Path

import pytest

from ifthendo import bootstrap
from ifthendo.adapters.env_file import EnvFileError, read_env_file


def test_values(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    path.write_text(
        "\ufeff# comment\n\nA=1\nB = two words # not a comment\n"
        'C="quoted"\nD=\'x=y\'\nEMPTY=\nE="\n',
        encoding="utf-8",
    )
    assert read_env_file(path) == {
        "A": "1",
        "B": "two words # not a comment",
        "C": "quoted",
        "D": "x=y",
        "E": '"',
    }


def test_a_missing_file_has_no_values(tmp_path: Path) -> None:
    assert read_env_file(tmp_path / ".env") == {}


@pytest.mark.parametrize("line", ["hunter2", "lower=hunter2", "export A=hunter2"])
def test_errors_name_the_line_but_not_its_text(tmp_path: Path, line: str) -> None:
    path = tmp_path / ".env"
    path.write_text(f"A=1\n{line}\n", encoding="utf-8")
    with pytest.raises(EnvFileError, match="line 2") as caught:
        read_env_file(path)
    assert "hunter2" not in str(caught.value)


def test_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".env").write_text("IFTHENDO_X=file\nMY_KEY=k\n", encoding="utf-8")
    monkeypatch.setenv("IFTHENDO_X", "environment")
    monkeypatch.setenv("OTHER_PROGRAMS_SECRET", "no")
    settings = bootstrap.load_settings(tmp_path)
    assert settings.secrets == {"IFTHENDO_X": "environment", "MY_KEY": "k"}
    assert settings.data_dir == tmp_path / "data"
    assert "environment" not in repr(settings)

    monkeypatch.setenv("IFTHENDO_DATA_DIR", str(tmp_path / "elsewhere"))
    assert bootstrap.load_settings(tmp_path).data_dir == tmp_path / "elsewhere"
