import pytest

from cyguide.pedagogy.courses import CourseBook, Provider
from cyguide.pedagogy.learning import LearningSession

pytestmark = pytest.mark.fast


def curriculum(provider: str) -> dict:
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


def make_providers(*names: str) -> tuple[Provider, ...]:
    return tuple(Provider.model_validate(curriculum(name)) for name in names)


class StubCourseSource:
    def __init__(
        self, providers: tuple[Provider, ...] | None = None, *, error: Exception | None = None
    ):
        self._providers = providers if providers is not None else make_providers("alpha", "beta")
        self._error = error
        self.calls = 0

    async def load(self) -> tuple[Provider, ...]:
        self.calls += 1
        if self._error is not None:
            raise self._error
        return self._providers


def test_curriculum_order_and_literal_content():
    book = CourseBook(make_providers("alpha", "beta"))
    assert tuple(p.id for p in book.providers) == ("alpha", "beta")
    assert book.provider.id == "alpha"
    assert book.course.id == "intro"
    assert book.lesson.body == "[bold]alpha[/bold]"
    assert book.lesson.tools == ()
    assert book.course.lessons[1].tools == ("unregistered-tool",)
    with pytest.raises(ValueError):
        book.lesson.body = "changed"


def test_positions_are_local_to_book_provider_and_course():
    providers = make_providers("alpha", "beta")
    book = CourseBook(providers)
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
    other = CourseBook(providers)
    assert (other.provider.id, other.course.id, other.lesson.id) == ("alpha", "intro", "read")


def test_unknown_selection_preserves_position():
    book = CourseBook(make_providers("alpha", "beta"))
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
        (0, {"name": "Alice\nBob"}),
        (2, {"body": "lesson\rhidden"}),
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
def test_invalid_curriculum_is_rejected(level, change):
    data = curriculum("secret")
    course = data["courses"][0]
    (data, course, course["lessons"][0])[level].update(change)
    with pytest.raises(ValueError):
        Provider.model_validate(data)


def test_empty_and_duplicate_providers_are_rejected():
    alpha = Provider.model_validate(curriculum("alpha"))
    for providers in ((), (alpha, alpha)):
        with pytest.raises(ValueError):
            CourseBook(providers)


@pytest.mark.asyncio
async def test_session_without_course_source():
    session = LearningSession(store=None, registry=None, execution=None)
    assert session.has_courses is False
    with pytest.raises(RuntimeError):
        await session.open_courses()


@pytest.mark.asyncio
async def test_session_loads_courses_on_demand_and_retains_reading_state():
    source = StubCourseSource()

    session = LearningSession(store=None, registry=None, execution=None, course_source=source)
    assert session.has_courses is True
    assert source.calls == 0

    book = await session.open_courses()
    assert source.calls == 1
    book.select_provider("beta")
    book.select_course("advanced")
    book.select_lesson("read")

    same_book = await session.open_courses()
    assert source.calls == 1
    assert same_book is book
    assert (same_book.provider.id, same_book.course.id, same_book.lesson.id) == (
        "beta",
        "advanced",
        "read",
    )


@pytest.mark.asyncio
async def test_sessions_isolate_course_reading_state():
    source = StubCourseSource()
    first = LearningSession(store=None, registry=None, execution=None, course_source=source)
    second = LearningSession(store=None, registry=None, execution=None, course_source=source)

    first_book = await first.open_courses()
    first_book.select_provider("beta")
    first_book.select_lesson("read")

    second_book = await second.open_courses()
    assert second_book is not first_book
    assert (second_book.provider.id, second_book.course.id, second_book.lesson.id) == (
        "alpha",
        "intro",
        "read",
    )


@pytest.mark.asyncio
async def test_open_courses_skips_tool_lookup_and_execution_with_missing_recipes():
    class ForbidRegistry:
        def get_tool(self, *_args, **_kwargs):
            raise AssertionError("open_courses must not look up tools")

        def list_tools(self, *_args, **_kwargs):
            raise AssertionError("open_courses must not list tools")

    class ForbidExecution:
        def __getattr__(self, name: str):
            raise AssertionError(f"open_courses must not access execution.{name}")

    source = StubCourseSource(make_providers("alpha"))
    session = LearningSession(
        store=None,
        registry=ForbidRegistry(),
        execution=ForbidExecution(),
        course_source=source,
    )
    book = await session.open_courses()
    book.select_lesson("try")
    assert book.lesson.tools == ("unregistered-tool",)


@pytest.mark.asyncio
async def test_open_courses_retries_after_load_or_validation_failure():
    source = StubCourseSource(error=OSError("offline"))
    session = LearningSession(store=None, registry=None, execution=None, course_source=source)

    with pytest.raises(OSError, match="offline"):
        await session.open_courses()
    assert source.calls == 1

    # Empty providers fail validation and should also remain retryable.
    source._error = None
    source._providers = ()
    with pytest.raises(ValueError):
        await session.open_courses()
    assert source.calls == 2

    source._providers = make_providers("alpha")
    book = await session.open_courses()
    assert source.calls == 3
    assert book.provider.id == "alpha"


@pytest.mark.asyncio
async def test_reset_starts_a_new_reading_position():
    session = LearningSession(
        store=None, registry=None, execution=None, course_source=StubCourseSource()
    )
    book = await session.open_courses()
    book.select_provider("beta")
    await session.reset_session()
    assert (await session.open_courses()).provider.id == "alpha"
