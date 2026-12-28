"""Provider-authored curricula and in-memory reading positions."""

from typing import Annotated, Protocol, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")]


def _plain_text(value: str) -> str:
    value = value.replace("\r\n", "\n")
    if not value.strip() or any(not char.isprintable() and char not in "\n\t" for char in value):
        raise ValueError("Expected nonempty plain text")
    return value


def _heading(value: str) -> str:
    if not value.strip() or not value.isprintable():
        raise ValueError("Expected a single-line heading")
    return value


Heading = Annotated[str, AfterValidator(_heading)]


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
    title: Heading
    body: Annotated[str, AfterValidator(_plain_text)]
    tools: Annotated[tuple[Identifier, ...], AfterValidator(_unique_tools)] = ()


class Course(_Item):
    title: Heading
    lessons: Annotated[tuple[Lesson, ...], AfterValidator(_validate_items)]


class Provider(_Item):
    name: Heading
    courses: Annotated[tuple[Course, ...], AfterValidator(_validate_items)]


class CourseSource(Protocol):
    """Load ordered curricula. Raise OSError for unavailable sources or ValueError for invalid data."""

    async def load(self) -> tuple[Provider, ...]: ...


def _find(items: tuple[T, ...], item_id: str) -> T:
    for item in items:
        if item.id == item_id:
            return item
    raise ValueError("Unknown curriculum identifier")


class CourseBook:
    """Preserve provider order and keep each course’s reading position in this session."""

    def __init__(self, providers: tuple[Provider, ...]):
        self.providers = _validate_items(tuple(providers))
        self._provider = self.providers[0]
        self._courses: dict[str, Course] = {}
        self._lessons: dict[tuple[str, str], Lesson] = {}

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
