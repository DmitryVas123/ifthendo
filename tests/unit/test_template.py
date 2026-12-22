import pytest

from ifthendo.domain.event import FieldValue
from ifthendo.domain.template import TemplateError, parse_template


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("New: {file.name}!", "New: a.gpx!"),
        ("{file.name}{file.size}", "a.gpx5"),
        ("no fields", "no fields"),
        ("", ""),
        ("{{file.name}}", "{file.name}"),
        ("{{{file.name}}}", "{a.gpx}"),
        ("Grüße\n{file.size}", "Grüße\n5"),
    ],
)
def test_render(text: str, expected: str) -> None:
    fields: dict[str, FieldValue] = {"file.name": "a.gpx", "file.size": 5}
    assert parse_template(text).render(fields) == expected


def test_a_value_is_never_evaluated_again() -> None:
    fields = {"file.name": "{file.path}", "file.path": "secret"}
    assert parse_template("{file.name}").render(fields) == "{file.path}"


@pytest.mark.parametrize(
    "text",
    [
        "{file.name.__class__}",
        "{__class__}",
        "{file[0]}",
        "{file.name!r}",
        "{file.size:>10}",
        "{}",
        "{ file.name }",
        "{file.name",
        "file.name}",
        "{a{b}}",
    ],
)
def test_anything_but_a_field_name_is_refused(text: str) -> None:
    with pytest.raises(TemplateError):
        parse_template(text)
