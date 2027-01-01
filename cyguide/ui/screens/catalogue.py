"""Shared two-pane library for Learn and Courses."""

from typing import ClassVar

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Input, Label, ListItem, ListView, Static

from cyguide.ui.widgets.panes import ScreenHeader, SearchWell
from cyguide.ui.widgets.resizer import ResizeHandle
from cyguide.ui.widgets.scrollbar import ThinScrollBarRender


class FlushRightScrollBarRender(ThinScrollBarRender):
    """Render the vertical scrollbar thumb flush against the right cell edge."""

    VERTICAL_THUMB: ClassVar[str] = "▐"


class CategoryHeaderItem(ListItem):
    """Separate groups without adding a keyboard stop."""

    disabled = True

    def __init__(self, category_name: str):
        super().__init__(classes="category_header_item")
        self.category_name = category_name

    def compose(self) -> ComposeResult:
        yield Label(self.category_name.upper(), classes="category_header_title", markup=False)


class CatalogueItem(ListItem):
    """A single-line sidebar row with an optional green completion checkmark."""

    def __init__(self, label: str, *, completed: bool = False, classes: str = ""):
        combined = f"catalogue_item {classes}".strip()
        super().__init__(classes=combined)
        self._label_text = label
        self._completed = completed

    def compose(self) -> ComposeResult:
        with Horizontal(classes="catalogue_item_row"):
            yield Label(self._label_text, classes="tool_name_label", markup=False)
            if self._completed:
                yield Label(
                    Text("✓", style="#34d399"),
                    classes="catalogue_done_mark",
                    markup=False,
                )


class CatalogueList(ListView):
    """Move between the visible groups without leaving a filtered list."""

    BINDINGS = [
        Binding("ctrl+down", "category(1)", "Next category", show=False),
        Binding("ctrl+up", "category(-1)", "Previous category", show=False),
    ]

    def on_mount(self) -> None:
        self.vertical_scrollbar.renderer = FlushRightScrollBarRender

    def action_category(self, direction: int) -> None:
        if self.index is None:
            return
        headings = [i for i, row in enumerate(self.children) if isinstance(row, CategoryHeaderItem)]
        current = sum(i < self.index for i in headings) - 1
        target = current + direction
        if 0 <= target < len(headings):
            self.index = headings[target] + 1
            self.scroll_to_widget(self.children[headings[target]], top=True, animate=False)


class CatalogueScreen(Screen):
    """A searchable list with a resizable preview and consistent keyboard navigation."""

    BINDINGS = [
        Binding("ctrl+u", "clear_search", "Clear search", show=False, priority=True),
        ("f1", "show_shortcuts", "Help"),
        ("ctrl+q", "app.quit", "Quit"),
    ]
    heading = ""
    noun = ""
    preview_hint = ""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._previous_focus = None
        self._last_refreshed_query: str | None = None

    def preview(self) -> Vertical:
        raise NotImplementedError

    def compose(self) -> ComposeResult:
        with Vertical(classes="app-frame"):
            yield Label(
                f"{self.heading.title()} needs 80 × 24.\nResize or press Esc to go back.",
                id="catalogue_minimum",
            )
            with Vertical(id="browser_container"):
                with ScreenHeader(id="browser_header_bar"):
                    yield Label(
                        Text.assemble(("›_ ", "bold #7dd3fc"), (self.heading, "bold #ececf0")),
                        id="browser_title",
                    )
                    yield Label("", id="browser_stats_badge")
                with Horizontal(id="browser_workspace"):
                    with Vertical(id="tool_catalog_pane", classes="sidebar-pane"):
                        yield SearchWell(
                            label="", placeholder=f"Find a {self.noun}…", id="search_bar"
                        )
                        yield CatalogueList(id="tool_list")
                    yield ResizeHandle(
                        target_id="tool_catalog_pane",
                        char="▏",
                        min_size=22,
                        max_size=60,
                        setting_key="learn_sidebar_width",
                        id="browser_sidebar_resizer",
                    )
                    yield self.preview()
            with Horizontal(id="catalogue_footer"):
                yield Static(
                    Text.assemble(
                        ("↑↓ ", "bold #38bdf8"),
                        "Select ",
                        self.noun,
                        "   ",
                        "Type to search   ",
                        ("Tab ", "bold #38bdf8"),
                        self.preview_hint,
                    )
                )
                yield Static(
                    Text.assemble(
                        ("F1 ", "bold #38bdf8"), "Help   ", ("Esc ", "bold #38bdf8"), "Back"
                    ),
                    id="catalogue_back",
                )

    def update_count(self, count: int) -> None:
        self.query_one("#browser_stats_badge", Label).update(
            f"{count} {self.noun}{'' if count == 1 else 's'}"
        )

    def on_mount(self) -> None:
        self._apply_responsive_layout(self.size)

    def on_resize(self, event: events.Resize) -> None:
        self._apply_responsive_layout(event.size)

    def _apply_responsive_layout(self, size) -> None:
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

        handle = self.query_one("#browser_sidebar_resizer", ResizeHandle)
        handle.max_size = max(handle.min_size, min(60, size.width - 48 - 1))
        preferred = self.app.settings.get("learn_sidebar_width")
        if type(preferred) is int:
            catalog = self.query_one("#tool_catalog_pane", Vertical)
            catalog.styles.width = max(handle.min_size, min(preferred, handle.max_size))

    def action_clear_search(self) -> None:
        if not self.has_class("too-small"):
            search = self.query_one("#search_input", Input)
            search.value = ""
            search.focus()

    async def on_input_changed(self, event: Input.Changed) -> None:
        # Textual serializes screen messages. Skip superseded queries without
        # cancelling a list rebuild midway through removing or mounting rows.
        if event.value == event.input.value and event.value != self._last_refreshed_query:
            await self.refresh_catalogue(event.value)

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.value != self._last_refreshed_query:
            await self.refresh_catalogue(event.value)
        self._open_selection()

    def on_key(self, event: events.Key) -> None:
        if self.has_class("too-small"):
            return
        search_input = self.query_one("#search_input", Input)
        listing = self.query_one("#tool_list", ListView)

        if event.key == "down" and search_input.has_focus:
            listing.focus()
            event.prevent_default()
            event.stop()
            return

        if event.key == "up" and listing.has_focus:
            if listing.index in (None, 0, 1):
                search_input.focus()
                event.prevent_default()
                event.stop()
                return

        if listing.has_focus and event.key == "right":
            self._open_selection()
            event.prevent_default()
            event.stop()
            return

        # Type-to-search: printable character pressed while the list is focused
        if (
            listing.has_focus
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

        # Backspace while the list is focused: delete last char and focus search input
        if listing.has_focus and event.key == "backspace":
            search_input.focus()
            if search_input.value:
                search_input.value = search_input.value[:-1]
                search_input.cursor_position = len(search_input.value)
            event.prevent_default()
            event.stop()
            return

    def action_show_shortcuts(self) -> None:
        self.app.action_show_hotkeys()

    async def refresh_catalogue(self, filter_text: str) -> None:
        raise NotImplementedError

    def _open_selection(self) -> None:
        raise NotImplementedError
