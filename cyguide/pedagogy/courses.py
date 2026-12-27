"""Provider-authored curricula and in-memory reading positions."""

from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")]


def _plain_text(value: str) -> str:
    if not value.strip() or any(not char.isprintable() and char not in "\n\t\r" for char in value):
        raise ValueError("Expected nonempty plain text")
    return value


Text = Annotated[str, AfterValidator(_plain_text)]


def _unique_tools(tools: tuple[str, ...]) -> tuple[str, ...]:
    if len(set(tools)) != len(tools):
        raise ValueError("Duplicate tool")
    return tools


class _Item(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    id: Identifier


T = TypeVar("T", bound=_Item)


def _validate_items(items: tuple[T, ...]) -> tuple[T, ...]:
    if not items:
        raise ValueError("At least one item is required")
    if len({item.id for item in items}) != len(items):
        raise ValueError(f"Duplicate {type(items[0]).__name__.lower()} ID")
    return items


class Lesson(_Item):
    title: Text
    body: Text
    tools: Annotated[tuple[Identifier, ...], AfterValidator(_unique_tools)] = ()


class Course(_Item):
    title: Text
    lessons: Annotated[tuple[Lesson, ...], AfterValidator(_validate_items)]


class Provider(_Item):
    name: Text
    courses: Annotated[tuple[Course, ...], AfterValidator(_validate_items)]


def _find(items: tuple[T, ...], item_id: str) -> T:
    for item in items:
        if item.id == item_id:
            return item
    raise ValueError("Unknown curriculum identifier")


class CourseBook:
    """Preserve provider order and keep each course’s reading position in this session."""

    def __init__(self, providers: tuple[Provider, ...]):
        self.providers = _validate_items(providers)
        self._provider = providers[0]
        self._courses: dict[str, Course] = {}
        self._lessons: dict[tuple[str, str], Lesson] = {}

    @classmethod
    def from_files(cls, paths: Iterable[Path]) -> "CourseBook":
        providers = []
        for path in paths:
            try:
                providers.append(Provider.model_validate_json(path.read_bytes()))
            except OSError:
                raise ValueError(f"Cannot read provider file {path.name!r}") from None
            except ValueError:
                raise ValueError(f"Invalid curriculum in {path.name!r}") from None
        return cls(tuple(providers))

    @property
    def provider(self) -> Provider:
        return self._provider

    @property
    def course(self) -> Course:
        return self._courses.get(self.provider.id, self.provider.courses[0])

    @property
    def lesson(self) -> Lesson:
        return self._lessons.get((self.provider.id, self.course.id), self.course.lessons[0])

    def select_provider(self, provider_id: str) -> None:
        self._provider = _find(self.providers, provider_id)

    def select_course(self, course_id: str) -> None:
        self._courses[self.provider.id] = _find(self.provider.courses, course_id)

    def select_lesson(self, lesson_id: str) -> None:
        self._lessons[self.provider.id, self.course.id] = _find(self.course.lessons, lesson_id)
