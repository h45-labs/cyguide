import json
from pathlib import Path

import pytest

from cyguide.pedagogy.courses import CourseBook

pytestmark = pytest.mark.fast


def curriculum(provider: str):
    lessons = [
        dict(id="read", title="Read", body=f"[bold]{provider}[/bold]"),
        dict(id="try", title="Try", body="Practice", tools=["unregistered-tool"]),
    ]
    if provider == "beta":
        lessons.reverse()
    return dict(
        id=provider,
        name=provider.upper(),
        courses=[dict(id=key, title=key.title(), lessons=lessons) for key in ("intro", "advanced")],
    )


@pytest.fixture
def paths(tmp_path: Path):
    files = []
    for key in ("alpha", "beta"):
        path = tmp_path / f"{key}.json"
        path.write_text(json.dumps(curriculum(key)))
        files.append(path)
    return files


def test_curriculum_order_and_literal_content(paths):
    book = CourseBook.from_files(iter(paths))
    assert tuple(p.id for p in book.providers) == ("alpha", "beta")
    assert book.provider.id == "alpha"
    assert book.course.id == "intro"
    assert book.lesson.body == "[bold]alpha[/bold]"
    assert book.lesson.tools == ()
    assert book.course.lessons[1].tools == ("unregistered-tool",)
    with pytest.raises(ValueError):
        book.lesson.body = "changed"


def test_positions_are_local_to_book_provider_and_course(paths):
    book = CourseBook.from_files(paths)
    book.select_lesson("try")
    book.select_course("advanced")
    assert book.lesson.id == "read"
    book.select_provider("beta")
    assert (book.course.id, book.lesson.id) == ("intro", "try")
    book.select_lesson("read")
    assert book.lesson.body == "[bold]beta[/bold]"
    book.select_provider("alpha")
    assert (book.course.id, book.lesson.id) == ("advanced", "read")
    book.select_course("intro")
    assert book.lesson.id == "try"
    book.select_provider("beta")
    assert book.lesson.id == "read"
    other = CourseBook.from_files(paths)
    assert (other.provider.id, other.course.id, other.lesson.id) == ("alpha", "intro", "read")


def test_unknown_selection_preserves_position(paths):
    book = CourseBook.from_files(paths)
    for select in (book.select_provider, book.select_course, book.select_lesson):
        with pytest.raises(ValueError):
            select("missing")
        assert (book.provider.id, book.course.id, book.lesson.id) == ("alpha", "intro", "read")


@pytest.mark.parametrize(
    "level, change",
    [
        (0, {"id": "../secret"}),
        (0, {"courses": []}),
        (0, {"name": " "}),
        (1, {"id": "bad id"}),
        (1, {"lessons": []}),
        (1, {"title": "\t"}),
        (2, {"id": ""}),
        (2, {"body": "\x1b[2Jhidden"}),
        (0, {"name": "title\x07"}),
        (2, {"body": " \n"}),
        (2, {"tools": [" "]}),
        (2, {"command": "secret"}),
        (2, {"tools": ["x", "x"]}),
        (1, {"id": "advanced"}),
        (2, {"id": "try"}),
    ],
)
def test_invalid_curriculum_is_rejected_without_echoing_input(tmp_path, level, change):
    data = curriculum("secret")
    course = data["courses"][0]
    (data, course, course["lessons"][0])[level].update(change)
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="^Invalid curriculum in ") as exc:
        CourseBook.from_files([path])
    assert "secret" not in str(exc.value)


def test_empty_duplicate_and_malformed_providers(paths):
    for files in ([], [paths[0], paths[0]]):
        with pytest.raises(ValueError):
            CourseBook.from_files(files)
    paths[1].write_bytes(b'{"secret":')
    with pytest.raises(ValueError, match="^Invalid curriculum in ") as exc:
        CourseBook.from_files(paths)
    assert "secret" not in str(exc.value)
