"""Personal learner Home screen for CyGuide."""

from __future__ import annotations

from rich.markup import escape
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, ListItem, ListView, Static

from cyguide import __version__
from cyguide.ui.home_history import HomeItem

CYAN = "#7dd3fc"
GREEN = "#34d399"
SLATE = "#a8b6ca"
WHITE = "#e2e8f0"
SIDEBAR_MIN_WIDTH = 110
RECENT_PREVIEW_LIMIT = 5
COMPACT_HEADER_WIDTH = 72
COMPACT_ACTIONS_WIDTH = 56


class HomeScreen(Screen[None]):
    """Interactive personal Home screen for first-launch and returning learners."""

    BINDINGS = [
        Binding("left,up", "focus_previous", "Previous", show=False),
        Binding("right,down", "focus_next", "Next", show=False),
        Binding("l,L", "open_learn", "Learn"),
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
        self._show_all_recent = False
        self._sidebar_hidden = False

    def compose(self) -> ComposeResult:
        with Horizontal(id="home_body"):
            with Vertical(id="home_sidebar", classes="dashboard_sidebar"):
                with Horizontal(classes="pane_header"):
                    yield Static(
                        Text("◆ NAVIGATION", style=f"bold {SLATE}"),
                        classes="pane_title",
                        markup=False,
                    )
                with ListView(id="home_nav_list"):
                    for label in ("Home", "Learn", "Practice", "Settings", "Help"):
                        prefix = ("▸ ", CYAN) if label == "Home" else ("▪ ", SLATE)
                        yield ListItem(
                            Static(Text.assemble(prefix, label), markup=False),
                            id=f"nav_{label.lower()}_item",
                        )

            with Vertical(id="home_content"):
                with Horizontal(id="home_header", classes="dashboard_header"):
                    yield Static(id="home_brand", markup=False)
                    yield Static(id="home_running_badge", markup=False, classes="hidden")

                with VerticalScroll(id="home_main_scroll"):
                    with Vertical(id="home_hero_pane", classes="dashboard_pane"):
                        yield Static(id="home_hero_kicker", classes="pane_title", markup=False)
                        yield Static(id="home_hero_title", markup=False)
                        yield Static(id="home_hero_subtitle", markup=False)
                        with Horizontal(id="home_hero_actions"):
                            yield Button(
                                Text("Resume"),
                                id="home_resume_btn",
                                classes="hidden",
                            )
                            yield Button(
                                Text("▸ Learn"),
                                id="home_learn_btn",
                            )
                            yield Button(Text("Practice"), id="home_practice_btn")

                    with Horizontal(id="home_secondary_row"):
                        with Vertical(id="home_recipes_pane", classes="dashboard_pane"):
                            with Horizontal(classes="pane_header"):
                                yield Static(
                                    Text("◆ EXPLORE RECIPES", style=f"bold {SLATE}"),
                                    id="home_recipes_title",
                                    classes="pane_title",
                                    markup=False,
                                )
                            yield ListView(id="home_recipes_list")
                            yield Button(
                                Text("▸ Browse all"),
                                id="home_browse_all_btn",
                            )

                        with Vertical(id="home_recent_pane", classes="dashboard_pane"):
                            with Horizontal(classes="pane_header"):
                                yield Static(
                                    Text("◆ YOUR FIRST SESSION", style=f"bold {SLATE}"),
                                    id="home_recent_title",
                                    classes="pane_title",
                                    markup=False,
                                )
                            yield ListView(id="home_recent_list")
                            with Vertical(id="home_recent_guide", classes="hidden"):
                                yield Static(
                                    Text("Learn", style=f"bold {CYAN}"),
                                    markup=False,
                                )
                                yield Static(
                                    Text("Explore tools and available recipes.", style=WHITE),
                                    markup=False,
                                )
                                yield Static(
                                    Text("Practice", style=f"bold {GREEN}"),
                                    markup=False,
                                )
                                yield Static(
                                    Text("Work in a personal workspace.", style=WHITE),
                                    markup=False,
                                )
                                yield Static(
                                    Text("Your latest session will appear here.", style=SLATE),
                                    markup=False,
                                )
                            yield Button(
                                Text("▸ View all sessions"),
                                id="home_view_all_btn",
                                classes="hidden",
                            )

        yield Footer()

    def on_mount(self) -> None:
        self._update_brand()
        self.set_interval(2, self._update_running_indicator)

    async def on_screen_resume(self) -> None:
        self._sidebar_hidden = self.app.home_history.sidebar_hidden
        self._apply_responsive_layout(self.size.width)
        await self._refresh_data()
        self._focus_default_button()

    def on_resize(self, event: events.Resize) -> None:
        self._apply_responsive_layout(event.size.width)

    def _focus_default_button(self) -> None:
        if self.app.screen is not self:
            return
        if self._recent_items:
            resume_btn = self.query_one("#home_resume_btn", Button)
            if not resume_btn.has_class("hidden"):
                resume_btn.focus()
                return
        self.query_one("#home_learn_btn", Button).focus()

    def _update_brand(self) -> None:
        brand = Text.assemble(
            ("◆ CyGuide", f"bold {CYAN}"),
            (f"  v{__version__}", SLATE),
            ("   Personal", WHITE),
        )
        self.query_one("#home_brand", Static).update(brand)

    def _apply_responsive_layout(self, width: int) -> None:
        screen_width = width if width > 0 else max(1, self.size.width)
        wide = screen_width >= SIDEBAR_MIN_WIDTH

        header = self.query_one("#home_header", Horizontal)
        header.set_class(screen_width < COMPACT_HEADER_WIDTH, "compact")

        actions = self.query_one("#home_hero_actions", Horizontal)
        actions.set_class(screen_width < COMPACT_ACTIONS_WIDTH, "compact")

        sidebar = self.query_one("#home_sidebar", Vertical)
        sidebar.set_class(not (wide and not self._sidebar_hidden), "hidden")

        secondary = self.query_one("#home_secondary_row", Horizontal)
        secondary.set_class(not wide, "stacked")

    async def _refresh_data(self) -> None:
        history = self.app.home_history
        self._recent_items = await history.recent()
        self._recipes = history.recipes()
        self._update_running_indicator()
        self._render_hero()
        await self._render_recipes()
        await self._render_recent()

    def _update_running_indicator(self) -> None:
        if self.app.screen is not self:
            return
        badge = self.query_one("#home_running_badge", Static)
        count = self.app.power_facade.get_active_jobs_count()
        if count > 0:
            badge.update(Text(f"● {count} running", style=GREEN))
            badge.remove_class("hidden")
        else:
            badge.update("")
            badge.add_class("hidden")

    def _render_hero(self) -> None:
        kicker = self.query_one("#home_hero_kicker", Static)
        title = self.query_one("#home_hero_title", Static)
        subtitle = self.query_one("#home_hero_subtitle", Static)
        resume_btn = self.query_one("#home_resume_btn", Button)
        learn_btn = self.query_one("#home_learn_btn", Button)

        if not self._recent_items:
            kicker.update(Text("◆ GET STARTED", style=f"bold {CYAN}"))
            title.update(Text("Welcome to CyGuide", style=f"bold {WHITE}"))
            subtitle.update(
                Text(
                    "Choose a tool to learn or open a workspace to practise.",
                    style=SLATE,
                )
            )
            resume_btn.add_class("hidden")
            learn_btn.label = Text("▸ Learn")
            return

        latest = self._recent_items[0]
        kind = latest.kind
        item_title = str(latest.title)
        when = str(latest.when)
        is_practice = kind == "Practice"

        kicker.update(
            Text(
                "◆ CONTINUE PRACTICE" if is_practice else "◆ CONTINUE LEARNING",
                style=f"bold {GREEN if is_practice else CYAN}",
            )
        )
        title.update(Text(item_title, style=f"bold {WHITE}"))
        subtitle.update(
            Text(f"{latest.workspace or kind}  ·  {latest.activity} {when}", style=SLATE)
        )

        resume_btn.remove_class("hidden")
        learn_btn.label = Text("Learn")

    async def _render_recipes(self) -> None:
        list_view = self.query_one("#home_recipes_list", ListView)
        await list_view.clear()

        title_text = "◆ EXPLORE TOOLS" if self.app.home_history.show_tools else "◆ EXPLORE RECIPES"
        self.query_one("#home_recipes_title", Static).update(
            Text.assemble(
                (title_text, f"bold {SLATE}"),
                (f"  {sum(count for _, count in self._recipes)}", CYAN),
            )
        )
        if not self._recipes:
            await list_view.append(
                ListItem(
                    Static(Text("No learning tools available.", style=SLATE), markup=False),
                    id="home_recipes_empty",
                    disabled=True,
                )
            )
            return

        rows = []
        for idx, (category, count) in enumerate(self._recipes):
            item_id = f"home_recipe_{idx}"
            label = Text.assemble(
                ("▪ ", SLATE),
                (str(category), WHITE),
            )
            rows.append(
                ListItem(
                    Static(label, markup=False),
                    Static(Text(str(count), style=SLATE), classes="dashboard_meta"),
                    classes="dashboard_row",
                    id=item_id,
                )
            )
        await list_view.extend(rows)
        list_view.index = 0

    async def _render_recent(self) -> None:
        title_widget = self.query_one("#home_recent_title", Static)
        list_view = self.query_one("#home_recent_list", ListView)
        guide = self.query_one("#home_recent_guide", Vertical)
        view_all_btn = self.query_one("#home_view_all_btn", Button)

        await list_view.clear()

        if not self._recent_items:
            title_widget.update(Text("◆ YOUR FIRST SESSION", style=f"bold {SLATE}"))
            view_all_btn.add_class("hidden")
            list_view.add_class("hidden")
            guide.remove_class("hidden")
            return

        title_widget.update(
            Text.assemble(
                ("◆ RECENT SESSIONS", f"bold {SLATE}"), (f"  {len(self._recent_items)}", CYAN)
            )
        )
        guide.add_class("hidden")
        list_view.remove_class("hidden")
        visible = (
            self._recent_items
            if self._show_all_recent
            else self._recent_items[:RECENT_PREVIEW_LIMIT]
        )

        rows = []
        for idx, item in enumerate(visible):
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
                ListItem(
                    Static(label, markup=False),
                    Static(Text(when, style=SLATE), classes="dashboard_meta"),
                    classes="dashboard_row",
                    id=item_id,
                )
            )
        await list_view.extend(rows)
        list_view.index = 0

        if len(self._recent_items) > RECENT_PREVIEW_LIMIT:
            if self._show_all_recent:
                view_all_btn.label = Text(f"▸ Show recent ({RECENT_PREVIEW_LIMIT})")
            else:
                view_all_btn.label = Text(f"▸ View all sessions ({len(self._recent_items)})")
            view_all_btn.remove_class("hidden")
        else:
            view_all_btn.add_class("hidden")

    def action_focus_previous(self) -> None:
        self.focus_previous()

    def action_focus_next(self) -> None:
        self.focus_next()

    def action_open_learn(self) -> None:
        self.app.switch_screen("tool_browser")

    def action_open_practice(self) -> None:
        self.app.switch_screen("dashboard")

    def action_toggle_sidebar(self) -> None:
        if self.size.width >= SIDEBAR_MIN_WIDTH:
            self._sidebar_hidden = not self._sidebar_hidden
            self.app.home_history.set_sidebar_hidden(self._sidebar_hidden)
            self._apply_responsive_layout(self.size.width)
            if self._sidebar_hidden:
                self._focus_default_button()

    def action_settings(self) -> None:
        self.app.action_show_config()

    def action_help(self) -> None:
        self.app.action_show_hotkeys()

    async def _resume_item(self, item: HomeItem) -> None:
        if not await self.app.home_history.resume(item):
            self.notify(f"Could not resume {escape(item.title)}.", severity="warning")
            await self._refresh_data()
            self._focus_default_button()

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id or ""
        if btn_id in ("home_learn_btn", "home_browse_all_btn"):
            self.action_open_learn()
        elif btn_id == "home_practice_btn":
            self.action_open_practice()
        elif btn_id == "home_resume_btn":
            if self._recent_items:
                await self._resume_item(self._recent_items[0])
        elif btn_id == "home_view_all_btn":
            self._show_all_recent = not self._show_all_recent
            await self._render_recent()

    async def on_list_view_selected(self, event: ListView.Selected) -> None:
        item_id = event.item.id or ""
        list_id = event.list_view.id or ""
        if list_id == "home_nav_list":
            if item_id == "nav_home_item":
                if self.app.screen is self:
                    self.query_one("#home_main_scroll", VerticalScroll).scroll_home(animate=False)
            elif item_id == "nav_learn_item":
                self.action_open_learn()
            elif item_id == "nav_practice_item":
                self.action_open_practice()
            elif item_id == "nav_settings_item":
                self.action_settings()
            elif item_id == "nav_help_item":
                self.action_help()
        elif list_id == "home_recipes_list" and self._recipes:
            self.app.open_recipe_category(self._recipes[event.index][0])
        elif list_id == "home_recent_list":
            await self._resume_item(self._recent_items[event.index])
