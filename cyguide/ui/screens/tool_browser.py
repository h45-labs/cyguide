from rich.text import Text
from textual import events, work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Input, Label, ListItem, ListView

from cyguide.coordination.ether.discovery import (
    Manifest,
    get_learning_recipes,
    learning_tools,
)
from cyguide.ui.screens.courses import CourseScreen
from cyguide.ui.widgets.panes import ScreenHeader, SearchWell
from cyguide.ui.widgets.tool_inspector import ToolInspectorPane

CANONICAL_CATEGORIES = [
    "Network Reconnaissance",
    "Web Enumeration",
    "Vulnerability Assessment",
]

CANONICAL_TOOL_ORDER = {
    "Network Reconnaissance": ["nmap", "whois", "subfinder", "dnspython", "netexec"],
    "Web Enumeration": ["gobuster", "ffuf", "http_probe"],
    "Vulnerability Assessment": ["nikto", "searchsploit", "nuclei", "sqlmap"],
}


def _category_sort_key(category: str) -> tuple[int, int | str]:
    """Sort canonical categories first in curriculum progression, then alphabetically."""
    try:
        return (0, CANONICAL_CATEGORIES.index(category))
    except ValueError:
        return (1, category.lower())


def _tool_sort_key(category: str, tool_name: str) -> tuple[int, int | str]:
    """Sort canonical tools in fixed pedagogical order, then alphabetically."""
    cat_order = CANONICAL_TOOL_ORDER.get(category, [])
    try:
        return (0, cat_order.index(tool_name))
    except ValueError:
        return (1, tool_name.lower())


def _match_score(tool_name: str, manifest: Manifest, query: str) -> int:
    """Score matching priority for instant search highlighting."""
    q = query.lower().strip()
    if not q:
        return 999
    name = tool_name.lower()
    if name == q:
        return 0  # Exact tool name match
    if name.startswith(q):
        return 1  # Prefix tool name match
    if q in name:
        return 2  # Substring tool name match
    if q in manifest.meta.one_line_summary.lower():
        return 3  # Summary match
    if q in manifest.meta.category.lower():
        return 4  # Category match
    return 5  # Recipe / flag match


class CategoryHeaderItem(ListItem):
    """Visual category separator item in the tool list."""

    disabled = True

    def __init__(self, category_name: str):
        super().__init__(classes="category_header_item")
        self.category_name = category_name

    def compose(self) -> ComposeResult:
        yield Label(self.category_name.upper(), classes="category_header_title", markup=False)


class ToolListItem(ListItem):
    """A clean, single-line item for the tool catalog."""

    def __init__(self, tool_name: str, manifest: Manifest):
        super().__init__(classes="tool_list_item")
        self.tool_name = tool_name
        self.manifest = manifest

    def compose(self) -> ComposeResult:
        with Horizontal(classes="tool_item_row"):
            yield Label(self.tool_name, classes="tool_name_label", markup=False)
            if count := len(get_learning_recipes(self.manifest)):
                noun = "recipe" if count == 1 else "recipes"
                yield Label(f"{count} {noun}", classes="tool_recipe_badge")


class CatalogueList(ListView):
    """Move between the visible groups without leaving a filtered list."""

    BINDINGS = [
        Binding("ctrl+down", "category(1)", "Next category", show=False),
        Binding("ctrl+up", "category(-1)", "Previous category", show=False),
    ]

    def action_category(self, direction: int) -> None:
        if self.index is None:
            return
        headings = [i for i, row in enumerate(self.children) if isinstance(row, CategoryHeaderItem)]
        current = sum(i < self.index for i in headings) - 1
        target = current + direction
        if 0 <= target < len(headings):
            self.index = headings[target] + 1
            self.scroll_to_widget(self.children[headings[target]], top=True, animate=False)


class ToolBrowserScreen(Screen):
    """Search the Learn catalogue and open a lesson without running a command."""

    BINDINGS = [
        Binding("ctrl+u", "clear_search", "Clear search", show=False, priority=True),
        ("f1", "show_shortcuts", "Help"),
        ("ctrl+o", "open_courses", "Courses"),
        ("escape", "nav_dashboard", "Back"),
        ("ctrl+q", "app.quit", "Quit"),
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.last_selected_tool: str | None = None
        self.initial_category = ""
        self._reset_query_on_resume = True
        self._last_refreshed_query: str | None = None
        self._return_focus = None
        self._scroll_positions = {}

    def compose(self) -> ComposeResult:
        yield Label("Learn needs 80 × 24.\nResize or press Esc to go back.", id="catalogue_minimum")
        with Vertical(id="browser_container"):
            with ScreenHeader(id="browser_header_bar"):
                yield Label(
                    Text.assemble(("›_ ", "bold #7dd3fc"), ("LEARN", "bold #ececf0")),
                    id="browser_title",
                    markup=False,
                )
                yield Label(
                    "↑↓ Move  Ctrl+↑↓ Group  Enter Open  Tab Details", id="browser_subtitle"
                )
                if self._has_courses():
                    yield Button(
                        "Courses",
                        id="open-courses",
                        classes="action-compact",
                        action="screen.open_courses",
                    )
                yield Label("0 tools", id="browser_stats_badge")

            yield SearchWell(
                placeholder="Tool, category, recipe or flag",
                hint="Ctrl+U clear",
                id="search_bar",
            )

            with Horizontal(id="browser_workspace"):
                with Vertical(id="tool_catalog_pane", classes="surface-pane"):
                    yield CatalogueList(id="tool_list")

                yield ToolInspectorPane()
        yield Footer()

    def on_resize(self, event: events.Resize) -> None:
        size = event.size
        self.set_class(size.width >= 110, "wide")
        was_small = self.has_class("too-small")
        small = size.width < 80 or size.height < 24
        if small and not was_small:
            self._previous_focus = self.focused
            self.set_focus(None)
        self.set_class(small, "too-small")
        if was_small and not small:
            target = self._previous_focus
            if target is None or not target.is_mounted or not target.display:
                target = self.query_one("#tool_list", ListView)
            target.focus()

    async def on_screen_resume(self) -> None:
        """Restore the catalogue after a lesson or dialog. Home starts a new search."""
        search = self.query_one("#search_input", Input)
        listing = self.query_one("#tool_list", ListView)
        fresh = self._reset_query_on_resume or bool(self.initial_category)
        if fresh:
            with self.prevent(Input.Changed):
                search.value = self.initial_category
        previous = self.last_selected_tool
        preferred = None if self.initial_category else previous
        self.initial_category = ""
        self._reset_query_on_resume = False
        await self.refresh_tools(search.value, preferred_tool=preferred)
        target = listing
        if not fresh and previous == self.last_selected_tool:
            for widget, position in self._scroll_positions.items():
                widget.scroll_to(y=position, animate=False)
            if self._return_focus and self._return_focus.focusable:
                target = self._return_focus
        if not self.has_class("too-small"):
            target.focus()

    def on_screen_suspend(self) -> None:
        self._return_focus = self.focused
        self._scroll_positions = {
            widget: widget.scroll_y for widget in self.query("ListView, VerticalScroll")
        }
        self.workers.cancel_group(self, "courses")

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "open_courses":
            return self._has_courses() and not self.has_class("too-small")
        return super().check_action(action, parameters)

    def _has_courses(self) -> bool:
        session = getattr(self.app, "learning_session", None)
        return getattr(session, "has_courses", False) is True

    @property
    def inspector(self) -> ToolInspectorPane:
        return self.query_one(ToolInspectorPane)

    def action_clear_search(self) -> None:
        if not self.has_class("too-small"):
            search = self.query_one("#search_input", Input)
            search.value = ""
            search.focus()

    async def refresh_tools(self, filter_text: str = "", preferred_tool: str | None = None) -> None:
        """Keep curriculum order while selecting the closest search result."""
        tool_list = self.query_one("#tool_list", ListView)
        query = filter_text.strip()
        if not query and not preferred_tool:
            preferred_tool = self.last_selected_tool or self.app.learning_mode_tool

        categories: dict[str, list[tuple[str, Manifest]]] = {}
        for name, manifest in learning_tools(self.app.registry, query):
            categories.setdefault(manifest.meta.category, []).append((name, manifest))

        rows: list[ListItem] = []
        best_index = None
        best_score = None
        for category in sorted(categories, key=_category_sort_key):
            rows.append(CategoryHeaderItem(category))
            tools = sorted(categories[category], key=lambda pair: _tool_sort_key(category, pair[0]))
            for name, manifest in tools:
                score = -1 if name == preferred_tool else _match_score(name, manifest, query)
                if best_score is None or score < best_score:
                    best_score, best_index = score, len(rows)
                rows.append(ToolListItem(name, manifest))

        count = len(rows) - len(categories)
        noun = "tool" if count == 1 else "tools"
        self.query_one("#browser_stats_badge", Label).update(f"{count} {noun}")
        await tool_list.clear()
        self._last_refreshed_query = filter_text
        if best_index is not None:
            await tool_list.extend(rows)
            tool_list.index = best_index
            selected = rows[best_index]
            assert isinstance(selected, ToolListItem)
            self.last_selected_tool = selected.tool_name
            await self.inspector.show_tool(selected.tool_name, selected.manifest)
        else:
            self.last_selected_tool = None
            empty_hint = f"No tools match '{filter_text}'" if filter_text else "No tools available."
            await tool_list.append(
                ListItem(
                    Label(
                        empty_hint,
                        markup=False,
                        classes="no_tools_found",
                    ),
                    classes="catalogue_empty",
                    disabled=True,
                )
            )
            await self.inspector.show_empty(
                "Clear search with Ctrl+U or try another tool, category, recipe or flag."
                if filter_text
                else "Open Courses to read local lessons."
                if self._has_courses()
                else "Press Ctrl+P and choose Tool Health to check installed tools."
            )

    async def on_input_changed(self, event: Input.Changed) -> None:
        # Textual serializes screen messages. Skip superseded queries without
        # cancelling a list rebuild midway through removing or mounting rows.
        if event.value == event.input.value and event.value != self._last_refreshed_query:
            await self.refresh_tools(event.value)

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.value != self._last_refreshed_query:
            await self.refresh_tools(event.value)
        self._open_selection()

    async def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        item = event.item
        if isinstance(item, ToolListItem) and item is event.list_view.highlighted_child:
            self.last_selected_tool = item.tool_name
            if item.tool_name != self.inspector.active_tool:
                await self.inspector.show_tool(item.tool_name, item.manifest)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.item is event.list_view.highlighted_child:
            self._open_selection()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "start_lesson_btn":
            self._open_selection()

    def on_key(self, event: events.Key) -> None:
        if self.has_class("too-small"):
            return
        search_input = self.query_one("#search_input", Input)
        tool_list = self.query_one("#tool_list", ListView)

        if event.key == "down" and search_input.has_focus:
            tool_list.focus()
            event.prevent_default()
            event.stop()
            return

        if event.key == "up" and tool_list.has_focus:
            if tool_list.index in (None, 0, 1):
                search_input.focus()
                event.prevent_default()
                event.stop()
                return

        if tool_list.has_focus and event.key == "right":
            self._open_selection()
            event.prevent_default()
            event.stop()
            return

        # Type-to-search: printable character pressed while tool list is focused
        if (
            tool_list.has_focus
            and event.is_printable
            and len(event.character or "") == 1
            and not event.key.startswith("ctrl+")
            and not event.key.startswith("alt+")
        ):
            search_input.focus()
            search_input.value += event.character
            search_input.cursor_position = len(search_input.value)
            event.prevent_default()
            event.stop()
            return

        # Backspace while tool list is focused: delete last char and focus search input
        if tool_list.has_focus and event.key == "backspace":
            search_input.focus()
            if search_input.value:
                search_input.value = search_input.value[:-1]
                search_input.cursor_position = len(search_input.value)
            event.prevent_default()
            event.stop()
            return

    @work(group="courses", exclusive=True)
    async def action_open_courses(self) -> None:
        if not self._has_courses() or self.app.screen is not self:
            return
        session = self.app.learning_session
        try:
            book = await session.open_courses()
        except (OSError, ValueError):
            # A validation error may contain provider text or local paths.
            self.notify("Unable to load courses. Try again.", title="Courses", severity="error")
            return
        if self.app.screen is self and session is self.app.learning_session:
            self.app.push_screen(CourseScreen(book))

    def _open_selection(self) -> None:
        if self.app.screen is not self or self.has_class("too-small"):
            return
        if self.query_one("#search_input", Input).value != self._last_refreshed_query:
            return
        selected = self.query_one("#tool_list", ListView).highlighted_child
        if isinstance(selected, ToolListItem):
            self.last_selected_tool = self.app.learning_mode_tool = selected.tool_name
            self.app.switch_screen("learning_mode")

    def action_show_shortcuts(self) -> None:
        self.app.action_show_hotkeys()

    def action_nav_dashboard(self) -> None:
        """Leave Learn without entering a Practice workspace."""
        self._reset_query_on_resume = True
        self.app.switch_screen("home" if self.app.chooser_enabled else "dashboard")
