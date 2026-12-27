"""Read provider-authored lessons from an already loaded course book."""

from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.content import Content
from textual.screen import Screen
from textual.widgets import Button, Static

from cyguide.pedagogy.courses import CourseBook


class CourseScreen(Screen[None]):
    BINDINGS = [
        ("p", "provider", "Next provider"),
        ("c", "course", "Next course"),
        ("left", "lesson(-1)", "Previous lesson"),
        ("right", "lesson(1)", "Next lesson"),
        ("escape", "back", "Back"),
    ]
    DEFAULT_CSS = """
    CourseScreen Horizontal { height: auto; }
    CourseScreen Button { width: 1fr; min-width: 0; }
    CourseScreen #reading { padding: 1 2; }
    """

    def __init__(self, book: CourseBook) -> None:
        super().__init__()
        self.book = book

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Button("P · Next provider", id="next-provider", action="screen.provider")
            yield Button("C · Next course", id="next-course", action="screen.course")
            yield Button("Esc · Close", action="screen.back")
        with VerticalScroll():
            yield Static(id="reading", markup=False)
        with Horizontal():
            yield Button("← Previous lesson", id="previous-lesson", action="screen.lesson(-1)")
            yield Button("Next lesson →", id="next-lesson", action="screen.lesson(1)")

    def on_mount(self) -> None:
        self._show_lesson()

    def _show_lesson(self) -> None:
        book = self.book
        lessons = book.course.lessons
        lesson = book.lesson
        index = lessons.index(lesson)
        tools = f"\n\nOptional tools: {', '.join(lesson.tools)}" if lesson.tools else ""
        text = Content.assemble(
            (book.provider.name, "bold #c89b3c"),
            f"  ·  {book.course.title}\n\n",
            (f"Lesson {index + 1} of {len(lessons)}", "dim"),
            ("  ·  " + lesson.title, "bold"),
            "\n\n",
            lesson.body,
            (tools, "italic"),
        )
        self.query_one("#reading", Static).update(text)
        self.query_one(VerticalScroll).scroll_home(animate=False)
        self.query_one("#next-provider", Button).disabled = len(book.providers) == 1
        self.query_one("#next-course", Button).disabled = len(book.provider.courses) == 1
        self.query_one("#previous-lesson", Button).disabled = index == 0
        self.query_one("#next-lesson", Button).disabled = index == len(lessons) - 1

    def action_provider(self) -> None:
        providers = self.book.providers
        index = providers.index(self.book.provider)
        self.book.select_provider(providers[(index + 1) % len(providers)].id)
        self._show_lesson()

    def action_course(self) -> None:
        courses = self.book.provider.courses
        index = courses.index(self.book.course)
        self.book.select_course(courses[(index + 1) % len(courses)].id)
        self._show_lesson()

    def action_lesson(self, step: int) -> None:
        lessons = self.book.course.lessons
        index = lessons.index(self.book.lesson) + step
        if 0 <= index < len(lessons):
            self.book.select_lesson(lessons[index].id)
            self._show_lesson()

    def action_back(self) -> None:
        self.dismiss()


class CourseReader(App[None]):
    """Open a curriculum without initializing a workbench, registry or tutor."""

    def __init__(self, book: CourseBook) -> None:
        super().__init__()
        self.book = book

    def on_mount(self) -> None:
        self.push_screen(CourseScreen(self.book), self.exit)
