"""Browse available courses without changing a reading position until a lesson opens."""

from rich.text import Text
from textual.screen import Screen
from textual.widgets import Button, Input, Label, ListItem, ListView

from cyguide.pedagogy.courses import Course, CourseBook, Provider
from cyguide.ui.screens.catalogue import CatalogueItem, CatalogueScreen, CategoryHeaderItem
from cyguide.ui.screens.learning import LearningModeScreen
from cyguide.ui.widgets.panes import CataloguePreview


def courses_available(screen: Screen) -> bool:
    session = getattr(screen.app, "learning_session", None)
    return getattr(session, "has_courses", False) is True


async def open_course_browser(screen: Screen) -> None:
    """Load the current curriculum and return to the originating screen on dismissal."""
    if screen.app.screen is not screen or not courses_available(screen):
        return
    session = screen.app.learning_session
    try:
        book = await session.open_courses()
    except (OSError, ValueError):
        # A validation error may contain provider text or local paths.
        screen.notify("Unable to load courses. Try again.", title="Courses", severity="error")
        return
    if screen.app.screen is screen and session is screen.app.learning_session:
        screen.app.push_screen(CourseBrowserScreen(book))


class CourseRow(CatalogueItem):
    def __init__(self, provider: Provider, course: Course, *, completed: bool = False):
        super().__init__(course.title, completed=completed, classes="course_row")
        self.provider = provider
        self.course = course
        self.key = (provider.id, course.id)


class CourseBrowserScreen(CatalogueScreen):
    heading = "COURSES"
    noun = "course"
    preview_hint = "Browse lessons"
    BINDINGS = [("escape", "dismiss", "Back")]

    def __init__(self, book: CourseBook):
        super().__init__()
        self.book = book
        self._shown: CourseRow | None = None
        self._returning = False
        self._return_focus = None
        self._scroll_positions: dict[object, float] = {}

    def preview(self) -> CataloguePreview:
        return CataloguePreview(
            Label("", id="course_title", markup=False),
            Label("", id="course_description", markup=False),
            Label("", id="syllabus_heading"),
            ListView(id="syllabus", classes="preview_viewport"),
            Button(
                "Enter  Start course",
                id="open_lesson",
                classes="action-compact action-primary",
                variant="primary",
            ),
            id="course_preview",
        )

    async def on_screen_resume(self) -> None:
        self._apply_responsive_layout(self.size)
        if self._last_refreshed_query is not None and not self._returning:
            return
        self._returning = False
        previous = self._shown.key if self._shown is not None else None
        await self.refresh_catalogue(self.query_one(Input).value)
        listing = self.query_one("#tool_list", ListView)
        current = listing.highlighted_child
        target = listing
        if isinstance(current, CourseRow) and current.key == previous:
            for widget, position in self._scroll_positions.items():
                widget.scroll_to(y=position, animate=False)
            if not listing.region.contains_region(current.region):
                listing.scroll_to_widget(current, animate=False)
            if self._return_focus and self._return_focus.focusable:
                target = self._return_focus
        if not self.has_class("too-small"):
            target.focus()

    def on_screen_suspend(self) -> None:
        self._return_focus = self.focused
        self._scroll_positions = {
            widget: widget.scroll_y for widget in self.query("ListView, VerticalScroll")
        }

    async def refresh_catalogue(self, filter_text: str) -> None:
        query = filter_text.strip().casefold()
        groups: dict[str, list[CourseRow]] = {"In progress": [], "Available": [], "Completed": []}
        for provider in self.book.providers:
            for course in provider.courses:
                if query and query not in f"{provider.name} {course.title}".casefold():
                    continue
                done = self.book.completed(provider.id, course.id)
                lesson_ids = {lesson.id for lesson in course.lessons}
                is_complete = bool(lesson_ids) and lesson_ids <= done
                row = CourseRow(provider, course, completed=is_complete)
                if is_complete:
                    groups["Completed"].append(row)
                elif self.book.position(provider.id, course.id):
                    groups["In progress"].append(row)
                else:
                    groups["Available"].append(row)

        listing = self.query_one("#tool_list", ListView)
        rows: list[ListItem] = []
        preferred = (self.book.provider.id, self.book.course.id)
        index = 1
        for heading, entries in groups.items():
            if entries:
                rows.append(CategoryHeaderItem(heading))
                for entry in entries:
                    if entry.key == preferred and (
                        self.book.position(*preferred) or self.book.completed(*preferred)
                    ):
                        index = len(rows)
                    rows.append(entry)
        self.update_count(sum(map(len, groups.values())))
        await listing.clear()
        self._last_refreshed_query = filter_text
        if rows:
            await listing.extend(rows)
            listing.index = index
            await self._show_course(listing.highlighted_child)
        else:
            self._shown = None
            self.query_one("#course_title", Label).update("No courses found")
            self.query_one("#course_description", Label).update(
                "Clear search with Ctrl+U or try a different course or provider."
            )
            for widget in self.query("#syllabus_heading, #syllabus, #open_lesson"):
                widget.display = False
            await self.query_one("#syllabus", ListView).clear()

    async def _show_course(self, row: ListItem | None) -> None:
        if not isinstance(row, CourseRow) or row is self._shown:
            return
        self._shown = row
        course = row.course
        position = self.book.position(*row.key)
        done = self.book.completed(*row.key)
        self.query_one("#course_title", Label).update(course.title)
        description = course.description or course.lessons[0].body.splitlines()[0]
        self.query_one("#course_description", Label).update(f"{row.provider.name} · {description}")
        for widget in self.query("#syllabus_heading, #syllabus, #open_lesson"):
            widget.display = True
        self.query_one("#syllabus_heading", Label).update(
            f"SYLLABUS  ·  {len(done)} of {len(course.lessons)} complete"
        )
        syllabus = self.query_one("#syllabus", ListView)
        await syllabus.clear()
        lessons = []
        for number, lesson in enumerate(course.lessons, 1):
            if lesson.id in done:
                prefix = ("✓   ", "#34d399")
            elif lesson == position:
                prefix = ("›   ", "#7dd3fc")
            else:
                prefix = (f"{number:02}  ", "#8e929d")
            lessons.append(ListItem(Label(Text.assemble(prefix, lesson.title))))
        await syllabus.extend(lessons)
        syllabus.index = course.lessons.index(position) if position else 0
        self._update_action()
        self.query_one(CataloguePreview).fit_content()

    def _update_action(self) -> None:
        row = self._shown
        index = self.query_one("#syllabus", ListView).index
        if row is None or index is None:
            return
        saved = self.book.position(*row.key)
        if not saved and index == 0:
            action = "Start course"
        elif saved == row.course.lessons[index]:
            action = f"Resume lesson {index + 1}"
        else:
            action = f"Open lesson {index + 1}"
        button = self.query_one("#open_lesson", Button)
        button.label = f"Enter  {action}"
        button.refresh(layout=True)

    async def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if event.item is not event.list_view.highlighted_child:
            return
        if event.list_view.id == "tool_list":
            await self._show_course(event.item)
        else:
            self._update_action()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.item is event.list_view.highlighted_child:
            self._open_selection()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "open_lesson":
            self._open_selection()

    def _open_selection(self) -> None:
        row = self._shown
        index = self.query_one("#syllabus", ListView).index
        if (
            row is None
            or index is None
            or self.has_class("too-small")
            or self.app.screen is not self
            or row is not self.query_one("#tool_list", ListView).highlighted_child
            or self.query_one(Input).value != self._last_refreshed_query
        ):
            return
        self.book.select_provider(row.provider.id)
        self.book.select_course(row.course.id)
        self._returning = True
        self.app.push_screen(
            LearningModeScreen(course_book=self.book, lesson_id=row.course.lessons[index].id)
        )
