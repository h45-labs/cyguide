"""Provider-authored curricula and persistent reading positions."""

from pathlib import Path
from typing import Annotated, Protocol, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from cyguide.common.json_io import write_private_json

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


PlainText = Annotated[str, AfterValidator(_plain_text)]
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
    body: PlainText
    tools: Annotated[tuple[Identifier, ...], AfterValidator(_unique_tools)] = ()


class Course(_Item):
    description: Heading | None = None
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


class _CourseState(BaseModel):
    """Only stable identifiers belong in the local progress file."""

    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1, le=1)
    positions: dict[str, dict[str, str]]
    completed: dict[str, dict[str, list[str]]]


class CourseProgress:
    """Re-read on each edit to preserve changes to other courses."""

    def __init__(self, directory: str | Path | None):
        self.path = Path(directory) / "course-progress.json" if directory else None
        self.state = _CourseState(version=1, positions={}, completed={})
        try:
            self.state = self._read()
        except (OSError, ValueError):
            # Keep the reader usable. A later edit must revalidate before replacing the file.
            pass

    def _read(self) -> _CourseState:
        if self.path is None:
            return self.state
        try:
            return _CourseState.model_validate_json(self.path.read_bytes())
        except FileNotFoundError:
            return _CourseState(version=1, positions={}, completed={})

    def _save(self, state: _CourseState) -> None:
        if self.path is not None:
            write_private_json(self.path, state.model_dump())
        self.state = state

    def set_position(self, provider_id: str, course_id: str, lesson_id: str) -> None:
        state = self._read()
        state.positions.setdefault(provider_id, {})[course_id] = lesson_id
        self._save(state)

    def toggle_complete(
        self, provider_id: str, course_id: str, lesson_id: str, valid_ids: set[str]
    ) -> set[str]:
        state = self._read()
        courses = state.completed.setdefault(provider_id, {})
        done = set(courses.get(course_id, ())) & valid_ids
        done ^= {lesson_id}
        if done:
            courses[course_id] = sorted(done)
        else:
            courses.pop(course_id, None)
            if not courses:
                del state.completed[provider_id]
        self._save(state)
        return done


class CourseBook:
    """Preserve provider order and keep each course’s reading position and completion."""

    def __init__(
        self,
        providers: tuple[Provider, ...],
        progress_dir: str | Path | None = None,
    ):
        self.providers = _validate_items(tuple(providers))
        self._provider = self.providers[0]
        self._courses: dict[str, Course] = {}
        self._lessons: dict[tuple[str, str], Lesson] = {}
        self._completed: dict[tuple[str, str], set[str]] = {}
        self._progress = CourseProgress(progress_dir)
        for provider in self.providers:
            for course in provider.courses:
                lessons_by_id = {lesson.id: lesson for lesson in course.lessons}
                saved_lesson_id = self._progress.state.positions.get(provider.id, {}).get(course.id)
                if saved_lesson_id in lessons_by_id:
                    self._lessons[(provider.id, course.id)] = lessons_by_id[saved_lesson_id]
                saved_completed = self._progress.state.completed.get(provider.id, {}).get(
                    course.id, ()
                )
                valid_completed = set(saved_completed) & lessons_by_id.keys()
                if valid_completed:
                    self._completed[(provider.id, course.id)] = valid_completed

    def _course_for(self, provider_id: str, course_id: str) -> Course:
        return _find(_find(self.providers, provider_id).courses, course_id)

    @property
    def provider(self) -> Provider:
        return self._provider

    @property
    def course(self) -> Course:
        return self._courses.get(self.provider.id, self.provider.courses[0])

    @property
    def lesson(self) -> Lesson:
        return self._lessons.get((self.provider.id, self.course.id), self.course.lessons[0])

    def position(self, provider_id: str, course_id: str) -> Lesson | None:
        self._course_for(provider_id, course_id)
        return self._lessons.get((provider_id, course_id))

    def completed(self, provider_id: str, course_id: str) -> frozenset[str]:
        self._course_for(provider_id, course_id)
        return frozenset(self._completed.get((provider_id, course_id), ()))

    def select_provider(self, provider_id: str) -> None:
        self._provider = _find(self.providers, provider_id)

    def select_course(self, course_id: str) -> None:
        self._courses[self.provider.id] = _find(self.provider.courses, course_id)

    def select_lesson(self, lesson_id: str) -> None:
        lesson = _find(self.course.lessons, lesson_id)
        # Keep reading possible even if the profile cannot be written.
        self._lessons[self.provider.id, self.course.id] = lesson
        self._progress.set_position(self.provider.id, self.course.id, lesson.id)

    def toggle_complete(self) -> bool:
        key = (self.provider.id, self.course.id)
        lesson_id = self.lesson.id
        valid_ids = {lesson.id for lesson in self.course.lessons}
        done = self._progress.toggle_complete(
            self.provider.id,
            self.course.id,
            lesson_id,
            valid_ids=valid_ids,
        )
        self._completed[key] = done
        return lesson_id in done
