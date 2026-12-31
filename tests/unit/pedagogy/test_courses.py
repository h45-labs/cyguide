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
    book.select_lesson("read")
    book.toggle_complete()
    await session.reset_session()
    fresh = await session.open_courses()
    assert fresh.provider.id == "alpha"
    assert fresh.position("beta", "intro") is None
    assert fresh.completed("beta", "intro") == frozenset()


def test_position_and_completion_are_isolated_per_provider_course_and_book():
    providers = make_providers("alpha", "beta")
    book = CourseBook(providers)

    assert book.position("alpha", "intro") is None
    assert book.position("alpha", "advanced") is None
    assert book.position("beta", "intro") is None
    assert book.completed("alpha", "intro") == frozenset()

    book.select_lesson("read")
    assert book.position("alpha", "intro") == book.lesson
    assert book.position("alpha", "advanced") is None

    assert book.toggle_complete() is True
    assert book.completed("alpha", "intro") == frozenset({"read"})
    assert book.completed("alpha", "advanced") == frozenset()
    assert book.completed("beta", "intro") == frozenset()

    book.select_lesson("try")
    assert book.toggle_complete() is True
    assert book.completed("alpha", "intro") == frozenset({"read", "try"})

    assert book.toggle_complete() is False
    assert book.completed("alpha", "intro") == frozenset({"read"})

    other = CourseBook(providers)
    assert other.position("alpha", "intro") is None
    assert other.completed("alpha", "intro") == frozenset()

    for invalid in (("missing", "intro"), ("alpha", "missing")):
        with pytest.raises(ValueError):
            book.position(*invalid)
        with pytest.raises(ValueError):
            book.completed(*invalid)


@pytest.mark.asyncio
async def test_course_reader_registers_position_and_toggles_completion():
    from textual.app import App
    from textual.widgets import Label, ListView, Static

    from cyguide.ui.screens.learning import LearningModeScreen

    book = CourseBook(make_providers("alpha", "beta"))

    class ReaderApp(App[None]):
        def on_mount(self) -> None:
            self.push_screen(LearningModeScreen(course_book=book))

    app = ReaderApp()
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, LearningModeScreen)

        # Opening the reader registers the current course position via select_lesson.
        assert book.position("alpha", "intro") is not None
        assert book.position("alpha", "intro").id == "read"
        assert book.position("alpha", "advanced") is None
        assert book.position("beta", "intro") is None

        recipe_list = screen.query_one("#recipe_list", ListView)
        assert recipe_list.has_focus and recipe_list.index == 0
        assert "0 of 2 complete" in str(screen.query_one("#tool_summary_header", Static).render())
        assert "✓" not in str(
            screen.query_one("#course_lesson_card .recipe_card_title", Label).render()
        )

        # M key marks complete and updates the sidebar row, header, and lesson card.
        await pilot.press("m")
        assert book.completed("alpha", "intro") == frozenset({"read"})
        assert "1 of 2 complete" in str(screen.query_one("#tool_summary_header", Static).render())
        assert "✓" in str(recipe_list.highlighted_child.query_one(".recipe_name", Label).render())
        assert "✓" in str(
            screen.query_one("#course_lesson_card .recipe_card_title", Label).render()
        )

        # Navigating to next lesson updates reading position and clears the card mark for the new lesson.
        await pilot.press("down", "enter")
        assert book.position("alpha", "intro").id == "try"
        assert "✓" not in str(
            screen.query_one("#course_lesson_card .recipe_card_title", Label).render()
        )

        # M marks the second lesson complete too.
        await pilot.press("m")
        assert book.completed("alpha", "intro") == frozenset({"read", "try"})
        assert "2 of 2 complete" in str(screen.query_one("#tool_summary_header", Static).render())

        # Navigating back preserves completion state and allows undoing with M.
        await pilot.press("up", "enter")
        assert book.position("alpha", "intro").id == "read"
        assert "✓" in str(
            screen.query_one("#course_lesson_card .recipe_card_title", Label).render()
        )

        await pilot.press("m")
        assert book.completed("alpha", "intro") == frozenset({"try"})
        assert "1 of 2 complete" in str(screen.query_one("#tool_summary_header", Static).render())
        assert "✓" not in str(
            screen.query_one("#course_lesson_card .recipe_card_title", Label).render()
        )


def test_course_progress_persists_positions_and_completion_across_restarts(tmp_path):
    providers = make_providers("alpha", "beta")
    progress_dir = tmp_path / "state"

    first = CourseBook(providers, progress_dir=progress_dir)
    first.select_lesson("try")
    assert first.toggle_complete() is True
    first.select_provider("beta")
    first.select_course("advanced")
    first.select_lesson("read")
    assert first.toggle_complete() is True

    progress_file = progress_dir / "course-progress.json"
    assert progress_file.exists()
    assert progress_dir.stat().st_mode & 0o777 == 0o700
    assert progress_file.stat().st_mode & 0o777 == 0o600

    restarted = CourseBook(providers, progress_dir=progress_dir)
    assert restarted.position("alpha", "intro").id == "try"
    assert restarted.completed("alpha", "intro") == frozenset({"try"})
    assert restarted.position("alpha", "advanced") is None
    assert restarted.completed("alpha", "advanced") == frozenset()
    assert restarted.position("beta", "advanced").id == "read"
    assert restarted.completed("beta", "advanced") == frozenset({"read"})

    restarted.select_provider("beta")
    restarted.select_course("advanced")
    assert restarted.lesson.id == "read"
    assert restarted.toggle_complete() is False

    third = CourseBook(providers, progress_dir=progress_dir)
    assert third.completed("beta", "advanced") == frozenset()
    assert third.completed("alpha", "intro") == frozenset({"try"})


def test_course_progress_filters_stale_ids_on_restore(tmp_path):
    import json

    progress_file = tmp_path / "course-progress.json"
    progress_file.write_text(
        json.dumps(
            {
                "version": 1,
                "positions": {
                    "alpha": {"intro": "stale-lesson", "removed-course": "read"},
                    "removed-provider": {"intro": "read"},
                },
                "completed": {
                    "alpha": {
                        "intro": ["read", "stale-lesson"],
                        "removed-course": ["read"],
                    },
                    "removed-provider": {"intro": ["read"]},
                },
            }
        ),
        encoding="utf-8",
    )

    book = CourseBook(make_providers("alpha"), progress_dir=tmp_path)
    assert book.position("alpha", "intro") is None
    assert book.completed("alpha", "intro") == frozenset({"read"})


@pytest.mark.parametrize(
    "raw", ["invalid json", "{}", '{"version": 2, "positions": {}, "completed": {}}']
)
def test_corrupted_course_progress_does_not_clobber_or_falsely_complete(tmp_path, raw):
    progress_file = tmp_path / "course-progress.json"
    progress_file.write_text(raw, encoding="utf-8")

    book = CourseBook(make_providers("alpha"), progress_dir=tmp_path)
    assert book.position("alpha", "intro") is None
    assert book.completed("alpha", "intro") == frozenset()

    with pytest.raises(ValueError):
        book.select_lesson("try")
    assert book.lesson.id == "try"
    assert progress_file.read_text(encoding="utf-8") == raw

    with pytest.raises(ValueError):
        book.toggle_complete()
    assert book.completed("alpha", "intro") == frozenset()
    assert progress_file.read_text(encoding="utf-8") == raw


def test_save_failure_propagates_and_avoids_false_completion(tmp_path, monkeypatch):
    book = CourseBook(make_providers("alpha"), progress_dir=tmp_path)

    def fail_write(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("cyguide.pedagogy.courses.write_private_json", fail_write)

    with pytest.raises(OSError, match="disk full"):
        book.select_lesson("try")
    assert book.lesson.id == "try"

    with pytest.raises(OSError, match="disk full"):
        book.toggle_complete()
    assert book.completed("alpha", "intro") == frozenset()


@pytest.mark.asyncio
async def test_learning_session_persists_course_progress_and_keeps_in_memory_isolated(tmp_path):
    source = StubCourseSource()
    first = LearningSession(
        store=None,
        registry=None,
        execution=None,
        course_source=source,
        course_progress_dir=tmp_path,
    )
    first_book = await first.open_courses()
    first_book.select_provider("beta")
    first_book.select_lesson("read")
    first_book.toggle_complete()

    second = LearningSession(
        store=None,
        registry=None,
        execution=None,
        course_source=source,
        course_progress_dir=tmp_path,
    )
    second_book = await second.open_courses()
    assert second_book.position("beta", "intro").id == "read"
    assert second_book.completed("beta", "intro") == frozenset({"read"})

    in_memory = LearningSession(
        store=None,
        registry=None,
        execution=None,
        course_source=source,
    )
    mem_book = await in_memory.open_courses()
    assert mem_book.position("beta", "intro") is None
    assert mem_book.completed("beta", "intro") == frozenset()


@pytest.mark.asyncio
async def test_app_wires_course_progress_dir_on_startup_and_db_switch(tmp_path):
    from cyguide.app import CyGuideApp

    source = StubCourseSource()
    memory_app = CyGuideApp(
        db_path=":memory:",
        data_dir=str(tmp_path),
        course_source=source,
    )
    async with memory_app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        mem_book = await memory_app.learning_session.open_courses()
        mem_book.select_lesson("try")
        mem_book.toggle_complete()
        assert not (tmp_path / "course-progress.json").exists()

        db_file = str(tmp_path / "switched.db")
        await memory_app.switch_database(db_file)
        file_book = await memory_app.learning_session.open_courses()
        file_book.select_lesson("try")
        file_book.toggle_complete()
        assert (tmp_path / "course-progress.json").exists()

        await memory_app.switch_database(":memory:")
        back_to_mem = await memory_app.learning_session.open_courses()
        assert back_to_mem.position("alpha", "intro") is None
        assert back_to_mem.completed("alpha", "intro") == frozenset()
