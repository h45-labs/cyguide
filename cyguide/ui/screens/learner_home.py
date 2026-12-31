"""Personal learner Home screen for CyGuide."""

from __future__ import annotations

import logging

from rich.markup import escape
from rich.text import Text
from textual import events, work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, ListItem, ListView, Static

from cyguide import __version__
from cyguide.coordination.dashboard import HomeItem
from cyguide.ui.presentation import (
    build_h45_watermark,
    build_hero_emblem,
    build_sidebar_brand,
    build_wordmark,
)
from cyguide.ui.screens.course_browser import courses_available, open_course_browser
from cyguide.ui.widgets.panes import (
    DashboardRow,
    PaneEmptyState,
    PaneHeader,
    PaneStatusItem,
    ScreenHeader,
    SidebarBrand,
)
from cyguide.ui.widgets.resizer import SIDEBAR_BINDINGS, ResizeHandle

logger = logging.getLogger(__name__)

CYAN = "#7dd3fc"
GREEN = "#34d399"
MUTED = "#8e929d"
WHITE = "#ececf0"
RED = "#f87171"
SIDEBAR_MIN_WIDTH = 110
SECONDARY_ROW_MIN_WIDTH = 80
COMPACT_HEADER_WIDTH = 72
COMPACT_ACTIONS_WIDTH = 64
TIMESTAMP_REFRESH_SECONDS = 60


class HomeScreen(Screen[None]):
    """Interactive personal Home screen for first-launch and returning learners."""

    BINDINGS = [
        *SIDEBAR_BINDINGS,
        *[
            Binding(key, f"move('{key}')", show=False, priority=True)
            for key in ("left", "right", "up", "down")
        ],
        Binding("l,L", "open_learn", "Learn"),
        Binding("c,C", "open_courses", "Courses"),
        Binding("p,P", "open_practice", "Practice"),
        Binding("ctrl+b", "toggle_sidebar", "Sidebar", show=False),
        Binding("s,S", "settings", "Settings", show=False),
        Binding("f1", "help", "Help"),
        Binding("q,Q", "app.quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._recent_items: list[HomeItem] = []
        self._recipes: list[tuple[str, int]] = []
        self._sidebar_hidden = False
        self._watermark_large: bool | None = None
        self._last_content = ""
        self._restore_focus = ""
        self._restore_scroll: dict[str, float] = {}
        self._metrics: tuple[int | None, int | None, int | None] = (None, None, None)
        self._rendered_recipes_state: tuple[int | None, tuple[tuple[str, int], ...]] | None = None
        self._rendered_recent_state: (
            tuple[bool, bool, tuple[tuple[str, str, str, str, str, str], ...]] | None
        ) = None

    def compose(self) -> ComposeResult:
        has_courses = courses_available(self)
        min_sidebar = max(22, build_sidebar_brand(f"  v{__version__}").cell_len + 2)
        with Vertical(classes="app-frame"):
            with Horizontal(id="home_body"):
                with Vertical(id="home_sidebar", classes="sidebar-pane"):
                    yield SidebarBrand(
                        build_sidebar_brand(f"  v{__version__}"),
                        id="home_sidebar_brand",
                    )
                    yield PaneHeader(Text("NAVIGATION", style=f"bold {MUTED}"))
                    with ListView(id="home_nav_list"):
                        for label in ("Home", "Learn", "Courses", "Practice"):
                            if label == "Courses" and not has_courses:
                                continue
                            prefix = ("▸ ", CYAN) if label == "Home" else ("  ", MUTED)
                            classes = "nav_active_route" if label == "Home" else ""
                            yield ListItem(
                                Static(Text.assemble(prefix, label), markup=False),
                                id=f"nav_{label.lower()}_item",
                                classes=classes,
                            )
                        yield ListItem(
                            Static("", markup=False),
                            id="nav_spacer",
                            classes="nav_spacer",
                            disabled=True,
                        )
                        yield ListItem(
                            Static(Text("APPLICATION", style=f"bold {MUTED}"), markup=False),
                            id="nav_application_heading",
                            classes="nav_section_heading",
                            disabled=True,
                        )
                        for label in ("Settings", "Help"):
                            yield ListItem(
                                Static(Text.assemble(("  ", MUTED), label), markup=False),
                                id=f"nav_{label.lower()}_item",
                            )
                    yield Static(
                        "", id="home_sidebar_status", classes="sidebar-status", markup=False
                    )

                yield ResizeHandle(
                    target_id="home_sidebar",
                    min_size=min_sidebar,
                    max_size=70,
                    setting_key="home_sidebar_width",
                    id="home_sidebar_resizer",
                )
                with Vertical(id="home_content"):
                    with ScreenHeader(id="home_header"):
                        yield Static(id="home_brand", markup=False)
                        yield Static(id="home_header_metrics", classes="hidden", markup=False)
                        yield Button(
                            Text(""),
                            id="home_running_badge",
                            classes="hidden",
                        )

                    with VerticalScroll(id="home_main_scroll"):
                        with Vertical(
                            id="home_hero_pane", classes="surface-pane surface-pane-accent"
                        ):
                            with Horizontal(id="home_hero_top"):
                                with Vertical(id="home_hero_copy"):
                                    yield Static(
                                        id="home_hero_kicker", classes="pane_title", markup=False
                                    )
                                    yield Static(id="home_hero_title", markup=False)
                                    yield Static(id="home_hero_subtitle", markup=False)
                                yield Static(build_hero_emblem(), id="home_hero_art", markup=False)
                            with Horizontal(id="home_hero_actions"):
                                yield Button(
                                    Text("▸ RESUME"),
                                    id="home_resume_btn",
                                    classes="hidden action-compact action-secondary",
                                )
                                yield Button(
                                    Text("▸ LEARN"),
                                    id="home_learn_btn",
                                    classes="action-compact action-primary",
                                )
                                if has_courses:
                                    yield Button(
                                        Text("COURSES"),
                                        id="home_courses_btn",
                                        classes="action-compact action-secondary",
                                    )
                                yield Button(
                                    Text("PRACTICE"),
                                    id="home_practice_btn",
                                    classes="action-compact action-secondary",
                                )
                                yield Static("[Enter] open", id="home_hero_hint", markup=False)

                        yield Static(id="home_metrics_inline", classes="hidden", markup=False)

                        with Horizontal(id="home_secondary_row"):
                            with Vertical(id="home_recipes_pane", classes="surface-pane"):
                                yield PaneHeader(
                                    Text("EXPLORE TOOLS", style=f"bold {MUTED}"),
                                    title_id="home_recipes_title",
                                )
                                yield ListView(id="home_recipes_list")
                                yield Button(
                                    Text("▸ Browse all"),
                                    id="home_browse_all_btn",
                                    classes="action-compact action-secondary",
                                )

                            with Vertical(id="home_recent_pane", classes="surface-pane"):
                                yield PaneHeader(
                                    Text("RECENT SESSIONS", style=f"bold {MUTED}"),
                                    title_id="home_recent_title",
                                )
                                yield ListView(id="home_recent_list")
                                yield PaneEmptyState(
                                    "No recent sessions",
                                    "Open a tool or workspace to start.",
                                    id="home_recent_guide",
                                    classes="hidden session_empty_card",
                                )

                        yield Static(
                            build_h45_watermark(large=False),
                            id="home_brand_watermark",
                            markup=False,
                        )

            yield Footer()

    def on_mount(self) -> None:
        viewport = self.query_one("#home_main_scroll", VerticalScroll)
        viewport.can_focus = False
        # Stacking the lists can change the scroll extent after the resize event.
        self.watch(viewport, "virtual_size", self._layout_changed, init=False)
        self.set_interval(TIMESTAMP_REFRESH_SECONDS, self._refresh_timestamps)
        self._sidebar_hidden = self.app.dashboard_service.sidebar_hidden
        self._apply_responsive_layout(
            self.size.width or self.app.size.width,
            self.size.height or self.app.size.height,
        )

    async def on_screen_resume(self) -> None:
        self._sidebar_hidden = self.app.dashboard_service.sidebar_hidden
        self._apply_responsive_layout(self.size.width, self.size.height)
        first_resume = not self._recent_items and self._restore_focus == "home_learn_btn"
        await self._refresh_data()
        for selector, scroll_y in self._restore_scroll.items():
            widget = self.query_one(f"#{selector}")
            if widget.display:
                widget.scroll_to(y=scroll_y, animate=False)
        self._focus_control("" if first_resume else self._restore_focus)
        self.call_after_refresh(self._ensure_focused_visible)

    def on_screen_suspend(self) -> None:
        self.workers.cancel_group(self, "courses")
        self._restore_focus = self.focused.id if self.focused else ""
        self._restore_scroll = {
            selector: self.query_one(f"#{selector}").scroll_y
            for selector in (
                "home_main_scroll",
                "home_nav_list",
                "home_recipes_list",
                "home_recent_list",
            )
        }

    def _actions(self) -> list[str]:
        return [b.id for b in self.query("#home_hero_actions Button") if b.display]

    def _focus_control(self, target: str = "") -> None:
        """Move to the nearest available control if a pane or action disappeared."""
        if target == "home_nav_list" and not self.query_one("#home_sidebar").display:
            target = self._last_content
        candidates = [target]
        if target == "home_recipes_list" or (
            "home_recent_list" in candidates and self.size.width < SECONDARY_ROW_MIN_WIDTH
        ):
            candidates.append("home_browse_all_btn")
        candidates.extend(self._actions())
        for name in candidates:
            if name:
                widget = self.query_one(f"#{name}")
                if widget.display and not widget.disabled:
                    break
        else:
            return
        self.set_focus(widget)
        widget.scroll_visible(animate=False)

    def action_move(self, direction: str) -> None:
        """Move by visible region. Each list keeps its own highlighted row."""
        nav = "home_nav_list"
        tools, recent = "home_recipes_list", "home_recent_list"
        browse = "home_browse_all_btn"
        jobs = "home_running_badge"
        current = self.focused.id if self.focused else None
        actions = self._actions()
        stacked = self.size.width < SECONDARY_ROW_MIN_WIDTH
        tools_start = tools if self._recipes else browse
        target = current
        if current == nav:
            if direction == "right":
                self._focus_control(self._last_content)
            elif direction in ("up", "down"):
                menu = self.query_one("#home_nav_list", ListView)
                indices = [i for i, row in enumerate(menu.children) if not row.disabled]
                if indices:
                    step = 1 if direction == "down" else -1
                    pos = indices.index(menu.index) if menu.index in indices else 0
                    menu.index = indices[(pos + step) % len(indices)]
            return
        if direction in ("left", "right"):
            left = direction == "left"
            if current in actions:
                index = actions.index(current) + (-1 if left else 1)
                if 0 <= index < len(actions):
                    target = actions[index]
            elif not stacked:
                if left and current == recent:
                    target = tools_start
                elif not left and current in (tools, browse) and self._recent_items:
                    target = recent
            if left and target == current and self.query_one("#home_sidebar").display:
                self._last_content = current or ""
                target = nav
        elif current == jobs:
            if direction == "down":
                target = actions[0]
        elif current in actions:
            if direction == "up":
                if self.query_one("#" + jobs).display:
                    target = jobs
            elif not stacked and current == "home_practice_btn" and self._recent_items:
                target = recent
            else:
                target = tools_start
        elif current in (tools, recent):
            view = self.query_one("#" + current, ListView)
            index = (view.index or 0) + (1 if direction == "down" else -1)
            if 0 <= index < len(view.children):
                view.index = index
                if view.highlighted_child is not None:
                    view.highlighted_child.scroll_visible(animate=False)
            elif index < 0:
                target = actions[0] if current == tools else (browse if stacked else actions[-1])
            elif current == tools:
                target = browse
        elif current == browse:
            if direction == "up":
                target = tools if self._recipes else actions[0]
            elif stacked and self._recent_items:
                target = recent
        if current != target or not current:
            self._focus_control(target or "")

    def on_resize(self, event: events.Resize) -> None:
        if self.app.screen is not self:
            return
        self._apply_responsive_layout(event.size.width, event.size.height)

    def _layout_changed(self) -> None:
        self.call_after_refresh(self._ensure_focused_visible)

    def _ensure_focused_visible(self) -> None:
        if self.app.screen is not self or self.focused is None:
            return
        if not self.focused.display or self.focused.disabled:
            self._focus_control(self.focused.id or "")
            return
        focused = self.focused
        focused.scroll_visible(animate=False, immediate=True)
        if isinstance(focused, ListView) and focused.highlighted_child is not None:
            focused.scroll_to_widget(focused.highlighted_child, animate=False, immediate=True)

    def _apply_responsive_layout(self, width: int, height: int = 0) -> None:
        screen_width = width if width > 0 else max(1, self.size.width)
        screen_height = height if height > 0 else max(1, self.size.height)
        wide_sidebar = screen_width >= SIDEBAR_MIN_WIDTH
        wide_panes = screen_width >= SECONDARY_ROW_MIN_WIDTH
        wide_header = screen_width >= COMPACT_HEADER_WIDTH

        actions = self.query_one("#home_hero_actions", Horizontal)
        actions.set_class(screen_width < COMPACT_ACTIONS_WIDTH, "compact")
        self.query_one("#home_hero_pane", Vertical).set_class(
            screen_width < COMPACT_ACTIONS_WIDTH, "compact"
        )
        self.query_one("#home_hero_art", Static).set_class(not wide_panes, "hidden")
        self.query_one("#home_hero_hint", Static).set_class(not wide_panes, "hidden")

        sidebar = self.query_one("#home_sidebar", Vertical)
        handle = self.query_one("#home_sidebar_resizer", ResizeHandle)
        visible = wide_sidebar and not self._sidebar_hidden
        sidebar.set_class(not visible, "hidden")
        handle.set_class(not visible, "hidden")
        if visible:
            # Leave room for two full panes and the one-column divider.
            handle.max_size = min(70, screen_width - SECONDARY_ROW_MIN_WIDTH - 1)
            preferred = self.app.settings.get("home_sidebar_width", 24)
            if type(preferred) is not int:
                preferred = 24
            sidebar.styles.width = max(handle.min_size, min(preferred, handle.max_size))

        self._render_metrics()
        self._set_primary_action(bool(self._recent_items) and not self._snapshot_error)
        self.query_one("#home_metrics_inline").set_class(wide_header, "hidden")
        self.query_one("#home_header_metrics").set_class(not wide_header, "hidden")
        if not sidebar.display and self.focused is self.query_one("#home_nav_list"):
            self._focus_control(self._last_content)

        secondary = self.query_one("#home_secondary_row", Horizontal)
        secondary.set_class(not wide_panes, "stacked")
        watermark = self.query_one("#home_brand_watermark", Static)
        show_watermark = wide_panes and screen_height >= 33
        if show_watermark:
            sidebar_w = (
                (sidebar.region.width + 1)
                if (visible and sidebar.region.width > 0)
                else (25 if visible else 0)
            )
            use_large = screen_height >= 39 and (screen_width - sidebar_w) >= 54
            if self._watermark_large != use_large:
                self._watermark_large = use_large
                watermark.update(build_h45_watermark(large=use_large))
        watermark.set_class(not show_watermark, "hidden")

    async def _refresh_data(self) -> None:
        recipes_list = self.query_one("#home_recipes_list", ListView)
        tool_index = recipes_list.index
        category = (
            self._recipes[tool_index][0]
            if tool_index is not None and 0 <= tool_index < len(self._recipes)
            else None
        )
        selected = self._selected_recent()
        try:
            snapshot = await self.app.dashboard_service.snapshot()
        except Exception:
            logger.warning("Failed to load dashboard snapshot")
            self._snapshot_error = True
            self._recent_items = []
            self._recipes = []
            self._metrics = (None, None, None)
        else:
            self._snapshot_error = False
            self._recent_items = list(snapshot.recent)
            self._recipes = list(snapshot.categories)
            self._metrics = (
                snapshot.tools,
                snapshot.workspaces,
                snapshot.practice_sessions,
            )

        self.update_running_indicator()
        self._render_hero()
        await self._render_recipes()
        if self._recipes:
            matched_tool = next(
                (i for i, (name, _) in enumerate(self._recipes) if name == category),
                None,
            )
            if matched_tool is not None:
                recipes_list.index = matched_tool
            elif tool_index is not None:
                recipes_list.index = min(tool_index, len(self._recipes) - 1)

        await self._render_recent(selected)

    def _selected_recent(self) -> HomeItem | None:
        index = self.query_one("#home_recent_list", ListView).index
        if index is not None and index < len(self._recent_items):
            return self._recent_items[index]
        return None

    def _running_items(self) -> list[HomeItem]:
        sessions = set(self.app.power_facade.running_session_ids())
        return [
            item for item in self._recent_items if item.kind == "Practice" and item.key in sessions
        ]

    def update_running_indicator(self) -> None:
        if self.app.screen is not self:
            return
        badge = self.query_one("#home_running_badge", Button)
        sessions = {item.key for item in self._recent_items if item.kind == "Practice"}
        count = sum(key in sessions for key in self.app.power_facade.running_session_ids())
        if count > 0:
            badge.label = Text(f"● {count} running", style=GREEN)
            badge.remove_class("hidden")
        else:
            badge.label = Text("")
            if badge.has_focus:
                self._focus_control()
            badge.add_class("hidden")

        self._render_metrics()

    def _render_metrics(self) -> None:
        def counts(compact: bool = False) -> Text:
            line = Text()
            for value, noun in zip(self._metrics, ("tool", "workspace", "session"), strict=True):
                if line:
                    line.append(" · ", MUTED)
                line.append(
                    str(value) if value is not None else "—", WHITE if value is not None else RED
                )
                label = noun if value == 1 else noun + "s"
                line.append(" WS" if compact and noun == "workspace" else f" {label}", MUTED)
            return line

        width = self.size.width
        badge = self.query_one("#home_running_badge", Button)
        sidebar_visible = self.query_one("#home_sidebar").display
        # A resized sidebar always leaves at least two panes of content.
        if sidebar_visible:
            width = SECONDARY_ROW_MIN_WIDTH
        available = max(1, (width - 2) - 4)  # Outer app frame (2) + header padding (3).
        if badge.display:
            available -= badge.get_content_width(self.size, self.size) + badge.styles.gutter.width
        inline = width < COMPACT_HEADER_WIDTH
        base_brand = (
            Text.assemble(
                ("›_", f"bold {CYAN}"), (" Home", f"bold {WHITE}"), ("  /  Overview", MUTED)
            )
            if sidebar_visible
            else build_wordmark(f"  v{__version__}")
        )
        budget = width - 3 if inline else available - build_wordmark().cell_len - 1
        summary = counts()
        if summary.cell_len > budget:
            summary = counts(compact=True)
        brand = base_brand
        room = available if inline else available - summary.cell_len - 1
        if width < COMPACT_ACTIONS_WIDTH or brand.cell_len > room:
            brand = (
                Text.assemble(("›_", f"bold {CYAN}"), (" Home", f"bold {WHITE}"))
                if sidebar_visible
                else build_wordmark()
            )
        self.query_one("#home_brand", Static).update(brand)
        status = self.query_one("#home_sidebar_status", Static)
        if self._metrics[0] is None:
            status.update(Text.assemble(("● ", RED), ("catalogue unavailable", MUTED)))
        else:
            tool_noun = "tool" if self._metrics[0] == 1 else "tools"
            status.update(
                Text.assemble(("● ", GREEN), (f"{self._metrics[0]} {tool_noun} ready", MUTED))
            )
        for widget in self.query("#home_header_metrics, #home_metrics_inline"):
            widget.update(summary)

    def _set_primary_action(self, resume_available: bool) -> None:
        resume_btn = self.query_one("#home_resume_btn", Button)
        learn_btn = self.query_one("#home_learn_btn", Button)
        resume_btn.set_class(resume_available, "action-primary")
        resume_btn.set_class(not resume_available, "action-secondary")
        learn_btn.set_class(not resume_available, "action-primary")
        learn_btn.set_class(resume_available, "action-secondary")
        compact_actions = (self.size.width or 80) < COMPACT_ACTIONS_WIDTH
        resume_btn.label = Text(
            ("RESUME" if compact_actions else "▸ RESUME") if resume_available else "RESUME"
        )
        learn_btn.label = Text(
            "LEARN" if resume_available else ("LEARN" if compact_actions else "▸ LEARN")
        )

    def _format_hero_subtitle(self, latest: HomeItem) -> Text:
        return Text.assemble(
            (latest.workspace or latest.kind, WHITE),
            ("  ·  ", "#52555e"),
            (f"{latest.activity} {latest.when}", MUTED),
        )

    def _render_hero(self) -> None:
        kicker = self.query_one("#home_hero_kicker", Static)
        title = self.query_one("#home_hero_title", Static)
        subtitle = self.query_one("#home_hero_subtitle", Static)
        resume_btn = self.query_one("#home_resume_btn", Button)

        if self._snapshot_error:
            kicker.update(Text("DASHBOARD UNAVAILABLE", style=f"bold {RED}"))
            title.update(Text("Could not load dashboard data", style=f"bold {WHITE}"))
            subtitle.update(
                Text(
                    "You can still browse tools or open workspaces below.",
                    style=MUTED,
                )
            )
            resume_btn.add_class("hidden")
            self._set_primary_action(False)
            return

        if not self._recent_items:
            kicker.update(Text("GET STARTED", style=f"bold {CYAN}"))
            title.update(Text("Welcome to CyGuide", style=f"bold {WHITE}"))
            subtitle.update(
                Text(
                    "Explore a tool, start a course or practise in a workspace."
                    if courses_available(self)
                    else "Choose a tool to learn or open a workspace to practise.",
                    style=MUTED,
                )
            )
            resume_btn.add_class("hidden")
            self._set_primary_action(False)
            return

        latest = self._recent_items[0]
        kind = latest.kind
        item_title = str(latest.title)
        is_practice = kind == "Practice"

        kicker.update(
            Text(
                "CONTINUE PRACTICE" if is_practice else "CONTINUE LEARNING",
                style=f"bold {GREEN if is_practice else CYAN}",
            )
        )
        title.update(Text(item_title, style=f"bold {WHITE}"))
        subtitle.update(self._format_hero_subtitle(latest))

        resume_btn.remove_class("hidden")
        self._set_primary_action(True)

    async def _render_recipes(self) -> None:
        list_view = self.query_one("#home_recipes_list", ListView)
        state = (self._metrics[0], tuple((str(c), int(n)) for c, n in self._recipes))
        if state == self._rendered_recipes_state and list_view.children:
            return
        self._rendered_recipes_state = state
        await list_view.clear()

        unavailable = self._metrics[0] is None
        list_view.disabled = not self._recipes
        total_text = "—" if unavailable else str(self._metrics[0])
        self.query_one("#home_recipes_title", Static).update(
            Text.assemble(
                ("EXPLORE TOOLS", f"bold {MUTED}"),
                (f"  {total_text}", RED if unavailable else CYAN),
            )
        )

        if unavailable:
            await list_view.append(
                PaneStatusItem(
                    Text("Tools unavailable. Check Settings → Tools.", style=RED),
                    id="home_recipes_error",
                )
            )
            return

        if not self._recipes:
            await list_view.append(
                PaneStatusItem(
                    Text("No tools. Check Settings → Tools.", style=MUTED),
                    id="home_recipes_empty",
                )
            )
            return

        rows = []
        for idx, (category, count) in enumerate(self._recipes):
            item_id = f"home_recipe_{idx}"
            label = Text(str(category), style=WHITE)
            rows.append(
                DashboardRow(
                    label,
                    Text(str(count), style=MUTED),
                    id=item_id,
                )
            )
        await list_view.extend(rows)
        list_view.index = 0

    async def _render_recent(self, selected: HomeItem | None = None) -> None:
        title_widget = self.query_one("#home_recent_title", Static)
        list_view = self.query_one("#home_recent_list", ListView)
        guide = self.query_one("#home_recent_guide", Vertical)

        previous_index = list_view.index or 0
        partial = None in self._metrics
        state = (
            self._snapshot_error,
            partial,
            tuple(
                (
                    str(i.kind),
                    str(i.key),
                    str(i.title),
                    str(i.workspace),
                    str(i.activity),
                    str(i.when),
                )
                for i in self._recent_items
            ),
        )
        if state == self._rendered_recent_state and (not self._recent_items or list_view.children):
            if self._recent_items:
                list_view.index = next(
                    (
                        i
                        for i, item in enumerate(self._recent_items)
                        if selected and (item.kind, item.key) == (selected.kind, selected.key)
                    ),
                    min(previous_index, len(self._recent_items) - 1),
                )
            return
        self._rendered_recent_state = state
        await list_view.clear()
        list_view.disabled = not self._recent_items
        if partial and not self._recent_items:
            title_widget.update(Text.assemble(("RECENT SESSIONS", f"bold {MUTED}"), ("  —", RED)))
            guide.add_class("hidden")
            list_view.remove_class("hidden")
            await list_view.append(
                PaneStatusItem(
                    Text("Recent sessions unavailable.", style=RED),
                    id="home_recent_error",
                )
            )
            return

        if not self._recent_items:
            title_widget.update(Text.assemble(("RECENT SESSIONS", f"bold {MUTED}"), ("  0", CYAN)))
            list_view.add_class("hidden")
            guide.remove_class("hidden")
            return

        suffix = "  partial" if partial else f"  {len(self._recent_items)}"
        title_widget.update(Text.assemble(("RECENT SESSIONS", f"bold {MUTED}"), (suffix, CYAN)))
        guide.add_class("hidden")
        list_view.remove_class("hidden")

        rows = []
        for idx, item in enumerate(self._recent_items):
            item_id = f"home_recent_{idx}"
            kind = str(item.kind)
            item_title = str(item.title)
            when = str(item.when)
            is_practice = kind == "Practice"
            dot_color = GREEN if is_practice else CYAN
            label = Text.assemble(
                ("● " if is_practice else "▸ ", dot_color),
                (f"{kind:<8} ", dot_color),
                (item_title, WHITE),
            )
            rows.append(
                DashboardRow(
                    label,
                    Text(when, style=MUTED),
                    id=item_id,
                )
            )
        await list_view.extend(rows)
        list_view.index = next(
            (
                i
                for i, item in enumerate(self._recent_items)
                if selected and (item.kind, item.key) == (selected.kind, selected.key)
            ),
            min(previous_index, len(self._recent_items) - 1),
        )

    def _refresh_timestamps(self) -> None:
        if self.app.screen is not self or not self._recent_items or self._snapshot_error:
            return
        self.query_one("#home_hero_subtitle", Static).update(
            self._format_hero_subtitle(self._recent_items[0])
        )
        list_view = self.query_one("#home_recent_list", ListView)
        for row, item in zip(list_view.children, self._recent_items, strict=False):
            row.query_one(".dashboard_meta", Static).update(Text(item.when, style=MUTED))

    def action_open_learn(self) -> None:
        if self._metrics[0] is None:
            self.notify("Tools unavailable. Check Settings → Tools.", severity="warning")
            return
        self.app.switch_screen("tool_browser")

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "open_courses":
            return courses_available(self)
        return super().check_action(action, parameters)

    @work(group="courses", exclusive=True)
    async def action_open_courses(self) -> None:
        await open_course_browser(self)

    def action_open_practice(self) -> None:
        self.app.switch_screen("dashboard")

    def action_shrink_sidebar(self) -> None:
        handle = self.query_one("#home_sidebar_resizer", ResizeHandle)
        if handle.display:
            handle.step(-4)

    def action_expand_sidebar(self) -> None:
        handle = self.query_one("#home_sidebar_resizer", ResizeHandle)
        if handle.display:
            handle.step(4)

    def action_toggle_sidebar(self) -> None:
        if self.size.width >= SIDEBAR_MIN_WIDTH:
            self._sidebar_hidden = not self._sidebar_hidden
            self.app.dashboard_service.set_sidebar_hidden(self._sidebar_hidden)
            self._apply_responsive_layout(self.size.width, self.size.height)

    def action_settings(self) -> None:
        self.app.action_show_config()

    def action_help(self) -> None:
        self.app.action_show_hotkeys()

    async def _resume_item(self, item: HomeItem) -> None:
        if not await self.app.resume_home_item(item):
            self.notify(f"Could not resume {escape(item.title)}.", severity="warning")
            previous = self.focused.id if self.focused else ""
            await self._refresh_data()
            self._focus_control(previous)

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id or ""
        if btn_id in ("home_learn_btn", "home_browse_all_btn"):
            self.action_open_learn()
        elif btn_id == "home_courses_btn":
            self.action_open_courses()
        elif btn_id == "home_practice_btn":
            self.action_open_practice()
        elif btn_id == "home_resume_btn":
            if self._recent_items:
                await self._resume_item(self._recent_items[0])
        elif btn_id == "home_running_badge":
            for item in self._running_items():
                if await self.app.resume_home_item(item, jobs=True):
                    return
            await self._refresh_data()
            self._focus_control()

    async def on_list_view_selected(self, event: ListView.Selected) -> None:
        item_id = event.item.id or ""
        list_id = event.list_view.id or ""
        if list_id == "home_nav_list":
            if item_id == "nav_home_item":
                if self.app.screen is self:
                    self._focus_control()
            elif item_id == "nav_learn_item":
                self.action_open_learn()
            elif item_id == "nav_courses_item":
                self.action_open_courses()
            elif item_id == "nav_practice_item":
                self.action_open_practice()
            elif item_id == "nav_settings_item":
                self.action_settings()
            elif item_id == "nav_help_item":
                self.action_help()
        elif list_id == "home_recipes_list" and self._recipes:
            if 0 <= event.index < len(self._recipes):
                self.app.open_recipe_category(self._recipes[event.index][0])
        elif list_id == "home_recent_list" and self._recent_items:
            if 0 <= event.index < len(self._recent_items):
                await self._resume_item(self._recent_items[event.index])
