from textual.widgets import Button, Input, Label, ListItem, ListView

from cyguide.coordination.ether.discovery import (
    Manifest,
    learning_tools,
)
from cyguide.ui.screens.catalogue import CatalogueItem, CatalogueScreen, CategoryHeaderItem
from cyguide.ui.screens.course_browser import courses_available
from cyguide.ui.widgets.tool_inspector import (
    ToolInspectorPane,
    completed_tool_recipes,
    is_tool_complete,
)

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


class ToolListItem(CatalogueItem):
    """A clean, single-line item for the tool catalog."""

    def __init__(self, tool_name: str, manifest: Manifest, *, completed: bool = False):
        super().__init__(tool_name, completed=completed, classes="tool_list_item")
        self.tool_name = tool_name
        self.manifest = manifest


class ToolBrowserScreen(CatalogueScreen):
    """Search the Learn catalogue and open a lesson without running a command."""

    heading = "LEARN"
    noun = "tool"
    preview_hint = "Preview"
    BINDINGS = [("escape", "nav_dashboard", "Back")]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.last_selected_tool: str | None = None
        self.initial_category = ""
        self._reset_query_on_resume = True
        self._return_focus = None
        self._scroll_positions = {}

    def preview(self) -> ToolInspectorPane:
        return ToolInspectorPane()

    async def on_screen_resume(self) -> None:
        """Restore the catalogue after a lesson or dialog. Home starts a new search."""
        self._apply_responsive_layout(self.size)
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
        await self.refresh_catalogue(search.value, preferred_tool=preferred)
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

    def _has_courses(self) -> bool:
        return courses_available(self)

    @property
    def inspector(self) -> ToolInspectorPane:
        return self.query_one(ToolInspectorPane)

    async def refresh_catalogue(
        self, filter_text: str = "", preferred_tool: str | None = None
    ) -> None:
        """Keep curriculum order while selecting the closest search result."""
        tool_list = self.query_one("#tool_list", ListView)
        query = filter_text.strip()
        if not query and not preferred_tool:
            preferred_tool = self.last_selected_tool or self.app.learning_mode_tool

        categories: dict[str, list[tuple[str, Manifest]]] = {}
        cards = self.app.study_cards
        needle = query.casefold()
        matches = frozenset(
            name
            for name, entries in cards.items()
            if needle and any(needle in card.name.casefold() for card in entries)
        )
        for name, manifest in learning_tools(self.app.registry, query, extra_matches=matches):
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
                done = is_tool_complete(
                    manifest,
                    cards.get(name, ()),
                    completed_tool_recipes(self.app, name),
                )
                rows.append(ToolListItem(name, manifest, completed=done))

        self.update_count(len(rows) - len(categories))
        await tool_list.clear()
        self._last_refreshed_query = filter_text
        if best_index is not None:
            await tool_list.extend(rows)
            tool_list.index = best_index
            selected = rows[best_index]
            assert isinstance(selected, ToolListItem)
            self.last_selected_tool = selected.tool_name
            await self.inspector.show_tool(
                selected.tool_name,
                selected.manifest,
                self.app.study_cards.get(selected.tool_name, ()),
            )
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
                else "Open Courses from Home to read local lessons."
                if self._has_courses()
                else "Press Ctrl+P and choose Tool Health to check installed tools."
            )

    async def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        item = event.item
        if isinstance(item, ToolListItem) and item is event.list_view.highlighted_child:
            self.last_selected_tool = item.tool_name
            if item.tool_name != self.inspector.active_tool:
                await self.inspector.show_tool(
                    item.tool_name, item.manifest, self.app.study_cards.get(item.tool_name, ())
                )

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.item is event.list_view.highlighted_child:
            self._open_selection()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "start_lesson_btn":
            self._open_selection()

    def _open_selection(self) -> None:
        if self.app.screen is not self or self.has_class("too-small"):
            return
        if self.query_one("#search_input", Input).value != self._last_refreshed_query:
            return
        selected = self.query_one("#tool_list", ListView).highlighted_child
        if isinstance(selected, ToolListItem):
            self.last_selected_tool = self.app.learning_mode_tool = selected.tool_name
            self.app.switch_screen("learning_mode")

    def action_nav_dashboard(self) -> None:
        """Leave Learn without entering a Practice workspace."""
        self._reset_query_on_resume = True
        self.app.switch_screen("home" if self.app.chooser_enabled else "dashboard")
