"""Unit tests for the Learn catalogue."""

import pytest
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Input, ListView, Static

from cyguide.app import CyGuideApp
from cyguide.ui.screens.tool_browser import (
    CANONICAL_CATEGORIES,
    CANONICAL_TOOL_ORDER,
    CategoryHeaderItem,
    ToolBrowserScreen,
    ToolInspectorPane,
    ToolListItem,
)

pytestmark = pytest.mark.usefixtures("lesson_catalog")


@pytest.mark.asyncio
async def test_tool_browser_deterministic_ordering():
    """Verify categories and tools follow canonical curriculum ordering deterministically."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)

        tool_list = screen.query_one("#tool_list", ListView)
        assert len(tool_list.children) > 0

        # Collect category headers and tool items in order
        categories_found = []
        tools_by_category = {}
        current_cat = None

        for item in tool_list.children:
            if isinstance(item, CategoryHeaderItem):
                current_cat = item.category_name
                categories_found.append(current_cat)
                tools_by_category[current_cat] = []
            elif isinstance(item, ToolListItem):
                assert current_cat is not None
                tools_by_category[current_cat].append(item.tool_name)

        # 1. Verify exact category order matches canonical curriculum
        assert categories_found == CANONICAL_CATEGORIES

        # 2. Verify exact tool order within each category matches dev specification
        for cat, expected_tools in CANONICAL_TOOL_ORDER.items():
            assert tools_by_category[cat] == expected_tools


@pytest.mark.asyncio
async def test_tool_browser_split_layout_and_inspector_live_update():
    """Verify Master-Detail layout panes and live inspector updates on navigation."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)

        # Verify layout components exist
        catalog_pane = screen.query_one("#tool_catalog_pane")
        inspector_pane = screen.query_one(ToolInspectorPane)
        search_input = screen.query_one("#search_input", Input)

        tool_list = screen.query_one("#tool_list", ListView)
        assert catalog_pane is not None
        assert inspector_pane is not None
        # Focus is directly on the tool list pane for instant keyboard sliding
        assert tool_list.has_focus
        assert not search_input.has_focus

        # The summary and recipes flow together at every width.
        preview = inspector_pane.query_one("#inspector_desc_scroll", VerticalScroll)
        assert preview.query_one("#inspector_recipes_card").display
        assert (
            preview.query_one("#inspector_desc_text").region.bottom
            <= preview.query_one("#inspector_recipes_card").region.y
        )

        # Initially, first tool (nmap) is active in inspector
        assert inspector_pane.active_tool == "nmap"
        assert len(inspector_pane.query(".inspector_recipe_row")) == 7
        desc_text = inspector_pane.query_one("#inspector_desc_text", Static)
        assert "RFC 793" not in str(desc_text.content)

        # Reloading the registry can replace the metadata for an existing name.
        manifest = app.registry.get_tool("nmap")["manifest"]
        manifest.meta.one_line_summary = "Updated lesson"
        await inspector_pane.show_tool("nmap", manifest)
        assert "Updated lesson" in str(desc_text.content)

        # Arrow down in list to next tool (whois)
        await pilot.press("down")
        await pilot.pause()
        assert tool_list.has_focus
        assert inspector_pane.active_tool == "whois"
        assert len(inspector_pane.query(".inspector_recipe_row")) == 3
        assert "Updated lesson" not in str(desc_text.content)

        # Press right arrow to launch the highlighted tool (whois) directly into learning mode
        await pilot.press("right")
        await pilot.pause()
        assert app.learning_mode_tool == "whois"
        assert app.screen.__class__.__name__ in ("LearningModeScreen", "LearningScreen")


@pytest.mark.asyncio
async def test_tool_browser_search_filter_and_empty_state():
    """Verify search filtering across tool names, categories, recipes, and flags."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        search_input = screen.query_one("#search_input", Input)
        inspector_pane = screen.query_one(ToolInspectorPane)

        # 1. Filter by tool name
        search_input.value = "gobuster"
        await pilot.pause()
        assert inspector_pane.active_tool == "gobuster"
        assert not inspector_pane.query_one("#inspector_recipes_card").display
        assert len(inspector_pane.query(".inspector_recipe_row")) == 0
        tool_items = screen.query(ToolListItem)
        assert len(tool_items) == 1
        assert tool_items[0].tool_name == "gobuster"
        assert str(screen.query_one("#browser_stats_badge").render()) == "1 tool"

        # 2. Filter by flag (e.g. -sV)
        search_input.value = "-sV"
        await pilot.pause()
        assert inspector_pane.active_tool == "nmap"

        # 3. Filter with no matches
        search_input.value = "nonexistent_query_xyz"
        await pilot.pause()
        assert inspector_pane.active_tool is None
        assert str(screen.query_one("#browser_stats_badge").render()) == "0 tools"
        empty_label = screen.query_one(".no_tools_found")
        assert "nonexistent_query_xyz" in str(empty_label.render())
        assert "clear" in str(inspector_pane.query_one("#inspector_desc_text").render()).lower()
        assert len(screen.query(ToolListItem)) == 0


@pytest.mark.asyncio
async def test_tool_browser_launch_actions():
    """Verify tool selection via Enter, click, and Start Lesson button."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        inspector_pane = screen.query_one(ToolInspectorPane)
        assert inspector_pane.active_tool == "nmap"

        # 1. Click Start Lesson button
        start_btn = inspector_pane.query_one("#start_lesson_btn", Button)
        start_btn.press()
        await pilot.pause()

        assert app.learning_mode_tool == "nmap"
        assert (
            app.screen.name == "learning_mode"
            or app.screen.__class__.__name__ == "LearningModeScreen"
        )


@pytest.mark.asyncio
async def test_tool_browser_type_to_search_and_enter_launch():
    """Verify auto-typing into search from list and pressing Enter launches closest match."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        search_input = screen.query_one("#search_input", Input)
        tool_list = screen.query_one("#tool_list", ListView)
        inspector_pane = screen.query_one(ToolInspectorPane)

        # 1. Move focus down to tool list
        await pilot.press("down")
        await pilot.pause()
        assert tool_list.has_focus

        # 2. Typing "/" from the list enters "/" literally into search_input
        await pilot.press("slash")
        await pilot.pause()
        assert search_input.has_focus and search_input.value == "/"

        # Clear and return to the list, then type "w", "h", "o" while list is focused
        await pilot.press("ctrl+u", "down", "w", "h", "o")
        await pilot.pause()

        # Search bar should receive the typed characters automatically
        assert search_input.value == "who"
        assert inspector_pane.active_tool == "whois"

        # 3. Pressing Enter should immediately launch the highlighted tool (whois)
        await pilot.press("enter")
        await pilot.pause()

        assert app.learning_mode_tool == "whois"
        assert (
            app.screen.name == "learning_mode"
            or app.screen.__class__.__name__ == "LearningModeScreen"
        )


@pytest.mark.asyncio
async def test_tool_browser_single_escape_and_fresh_resume():
    """Verify single escape exits directly to dashboard and fresh resume with no duplication."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        search_input = screen.query_one("#search_input", Input)
        inspector_pane = screen.query_one(ToolInspectorPane)

        # 1. Type filter
        search_input.value = "nuclei"
        await pilot.pause()
        assert inspector_pane.active_tool == "nuclei"

        # 2. Single escape immediately exits to dashboard
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen.__class__.__name__ in ("DashboardScreen", "HomeScreen")

        # 3. Resuming tool_browser returns to fresh search bar but preserves active tool highlighter
        await app.switch_screen("tool_browser")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        # Search input is completely fresh and clean
        assert screen.query_one("#search_input", Input).value == ""
        # Highlighter stays on the same tool option as before entering (nuclei)
        assert screen.query_one(ToolInspectorPane).active_tool == "nuclei"
        assert len(screen.query_one(ToolInspectorPane).query(".inspector_recipe_row")) == 5


@pytest.mark.asyncio
async def test_tool_sidebar_completion_checkmarks_and_alignment(monkeypatch):
    """Verify green ✓ only on nonempty all-complete tools, matching inspector logic, aligned with flush scrollbar."""
    from types import SimpleNamespace

    from cyguide.pedagogy.study import StudyCard

    cards = {
        "ffuf": (),  # Empty recipe & card set -> never marked complete
        "gobuster": (
            StudyCard(name="Gobuster A", description="A"),
            StudyCard(name="Gobuster B", description="B"),
        ),
    }
    app = CyGuideApp(db_path=":memory:", study_cards=cards)

    # Ensure refresh_catalogue does not trigger per-tool installation IO.
    calls = []
    monkeypatch.setattr(
        "cyguide.ui.screens.tool_browser.is_installed",
        lambda *a, **kw: calls.append(a),
        raising=False,
    )

    async with app.run_test(size=(80, 24)) as pilot:
        # Pre-mark:
        # - ffuf has a stale mark but 0 current recipes/cards -> must stay unmarked
        # - gobuster has 1 of 2 cards (partial) -> must stay unmarked
        # - whois has 0 marks (undone) -> must stay unmarked
        app.dashboard_service.toggle_recipe_complete("ffuf", "Ghost Recipe")
        app.dashboard_service.toggle_recipe_complete("gobuster", "Gobuster A")

        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        assert calls == []

        items = {item.tool_name: item for item in screen.query(ToolListItem)}
        assert not items["ffuf"].query(".catalogue_done_mark")
        assert not items["gobuster"].query(".catalogue_done_mark")
        assert not items["whois"].query(".catalogue_done_mark")

        # Complete all current recipes for nmap and all bundled cards for gobuster.
        nmap_recipes = app.registry.get_tool("nmap")["manifest"].learning.recipes
        for recipe in nmap_recipes:
            app.dashboard_service.toggle_recipe_complete("nmap", recipe.name)
        app.dashboard_service.toggle_recipe_complete("gobuster", "Gobuster B")

        # Refresh and verify only nmap and gobuster show green ✓.
        await screen.refresh_catalogue("")
        await pilot.pause()

        items = {item.tool_name: item for item in screen.query(ToolListItem)}
        for done_tool in ("nmap", "gobuster"):
            mark = items[done_tool].query_one(".catalogue_done_mark")
            rendered = mark.render()
            assert "✓" in str(rendered)
            assert any(span.style == "#34d399" for span in rendered.spans)
        assert not items["ffuf"].query(".catalogue_done_mark")
        assert not items["whois"].query(".catalogue_done_mark")

        # Labels stay left-aligned at the exact same x whether marked or unmarked.
        label_xs = {item.query_one(".tool_name_label").region.x for item in items.values()}
        assert len(label_xs) == 1

        # Scrollbar remains flush right.
        listing = screen.query_one("#tool_list", ListView)
        scrollbar = listing.vertical_scrollbar
        assert scrollbar.display
        assert (
            scrollbar.region.right
            == listing.region.right
            == screen.query_one("#tool_catalog_pane").region.right
        )

        # Verify manifest recipes take precedence over bundled cards if both exist.
        from cyguide.ui.widgets.tool_inspector import is_tool_complete

        nmap_manifest = app.registry.get_tool("nmap")["manifest"]
        extra_cards = (StudyCard(name="Extra Card", description="X"),)
        assert is_tool_complete(
            nmap_manifest,
            extra_cards,
            frozenset(r.name for r in nmap_recipes),
        )
        assert not is_tool_complete(
            nmap_manifest,
            extra_cards,
            frozenset({"Extra Card"}),
        )
        assert not is_tool_complete(
            SimpleNamespace(learning=None),
            (),
            frozenset({"Stale"}),
        )

        # Verify no duplicated items in tool list or recipes in inspector
        tool_items = [item.tool_name for item in screen.query(ToolListItem)]
        assert len(tool_items) == len(set(tool_items))

        # 4. Enter learning mode for nuclei, press Esc to return, verify query & tool are preserved
        search_input = screen.query_one("#search_input", Input)
        search_input.value = "nuclei"
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert app.screen.__class__.__name__ in ("LearningModeScreen", "LearningScreen")

        await pilot.press("escape")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        assert screen.query_one("#search_input", Input).value == "nuclei"
        assert screen.query_one(ToolInspectorPane).active_tool == "nuclei"


@pytest.mark.asyncio
async def test_tool_browser_opens_only_the_current_search_result():
    """Verify Enter/Right never launch a stale tool during rapid edits or on zero matches."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        search_input = screen.query_one("#search_input", Input)
        tool_list = screen.query_one("#tool_list", ListView)
        inspector_pane = screen.query_one(ToolInspectorPane)
        assert inspector_pane.active_tool == "nmap"

        # 1. Immediate Enter after typing a zero-match query
        search_input.focus()
        search_input.value = "nonexistent_query_xyz"
        await pilot.press("enter")
        await pilot.pause()
        assert app.screen is screen
        assert inspector_pane.active_tool is None
        assert str(screen.query_one("#browser_stats_badge").render()) == "0 tools"

        # 2. Moving focus to empty list and pressing Enter or Right must not launch stale tool
        tool_list.focus()
        await pilot.press("enter")
        await pilot.press("right")
        await pilot.pause()
        assert app.screen is screen

        # 3. Rapid query change followed by immediate Enter launches the new match, not stale one
        search_input.focus()
        search_input.value = "gobuster"
        search_input.value = "whois"
        await pilot.press("enter")
        await pilot.pause()
        assert app.learning_mode_tool == "whois"
        assert app.screen.__class__.__name__ in ("LearningModeScreen", "LearningScreen")


@pytest.mark.asyncio
async def test_tool_browser_category_filtering_and_help_roundtrip():
    """Verify Home category filtering and Help roundtrip preserve query and selection."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await pilot.pause()

        # 1. Open category from Home (before tool_browser is mounted)
        app.open_recipe_category("Web Enumeration")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        assert screen.query_one("#search_input", Input).value == "Web Enumeration"
        tool_names = [item.tool_name for item in screen.query(ToolListItem)]
        assert tool_names == ["gobuster", "ffuf", "http_probe"]
        assert str(screen.query_one("#browser_stats_badge").render()) == "3 tools"

        # Move to second tool in filtered list (ffuf)
        await pilot.press("down")
        await pilot.pause()
        assert screen.query_one(ToolInspectorPane).active_tool == "ffuf"

        # 2. Help roundtrip (F1 -> Esc) preserves query and selected tool
        await pilot.press("f1")
        await pilot.pause()
        assert app.screen is not screen
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is screen
        assert screen.query_one("#search_input", Input).value == "Web Enumeration"
        assert screen.query_one(ToolInspectorPane).active_tool == "ffuf"

        # 3. Exit to Home resets query, then another category filter works on already-mounted screen
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen.__class__.__name__ in ("DashboardScreen", "HomeScreen")

        app.open_recipe_category("Vulnerability Assessment")
        await pilot.pause()
        assert app.screen is screen
        assert screen.query_one("#search_input", Input).value == "Vulnerability Assessment"
        tool_names = [item.tool_name for item in screen.query(ToolListItem)]
        assert tool_names == ["nikto", "searchsploit", "nuclei", "sqlmap"]


@pytest.mark.asyncio
async def test_tool_browser_focus_keys_tab_and_no_unintended_launch():
    """Verify input editing keys, Tab to inspector/action, and no launches when focus elsewhere."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        assert not screen.query("#open-courses")
        search_input = screen.query_one("#search_input", Input)
        desc_scroll = screen.query_one("#inspector_desc_scroll", VerticalScroll)

        # 1. Right/Left in empty or populated search_input must not launch
        search_input.focus()
        await pilot.press("right")
        await pilot.pause()
        assert app.screen is screen

        search_input.value = "nmap"
        await pilot.pause()
        await pilot.press("left", "backspace", "a")
        await pilot.pause()
        assert search_input.value == "nmap"
        assert app.screen is screen

        # 2. Tab reaches inspector scroll; keys there don't launch
        visited_ids = set()
        for _ in range(10):
            await pilot.press("tab")
            await pilot.pause()
            if screen.focused and screen.focused.id:
                visited_ids.add(screen.focused.id)
        assert "inspector_desc_scroll" in visited_ids
        assert "open-courses" not in visited_ids

        desc_scroll.focus()
        await pilot.press("up", "right", "enter", "space")
        await pilot.pause()
        assert app.screen is screen
        assert desc_scroll.has_focus


@pytest.mark.asyncio
async def test_tool_browser_search_bar_flat_layout_and_alignment():
    """Verify single-line full-width search field layout, focus rails, and alignment at 80x24 and 160x42."""
    from textual.widgets import Label

    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(80, 24)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        assert not screen.has_class("wide")

        search_bar = screen.query_one("#search_bar", Horizontal)
        search_label = screen.query_one("#search_label", Label)
        search_input = screen.query_one("#search_input", Input)
        tool_list = screen.query_one("#tool_list", ListView)
        workspace = screen.query_one("#browser_workspace", Horizontal)
        catalog_pane = screen.query_one("#tool_catalog_pane")
        resizer = screen.query_one("#browser_sidebar_resizer")
        inspector_pane = screen.query_one(ToolInspectorPane)

        # 80x24: single-line search stays inside the sidebar
        assert search_bar.region.height == 3
        assert search_input.region.height == 1
        assert not search_label.display
        assert search_input.region.x == search_bar.region.x + 2
        assert search_bar.styles.border_top[0] in ("", "none")
        assert search_bar.styles.border_right[0] in ("", "none")
        assert search_bar.styles.border_bottom[0] in ("", "none")
        assert search_bar.styles.border_left[0] == "wide"
        assert search_input.styles.border_top[0] in ("", "none")
        assert search_input.styles.border_left[0] in ("", "none")
        assert catalog_pane.region.contains_region(search_bar.region)
        assert search_bar.region.right < inspector_pane.region.x
        assert workspace.region.right == inspector_pane.region.right == 80
        assert resizer.region.x == catalog_pane.region.right
        assert inspector_pane.region.x == resizer.region.right
        assert inspector_pane.region.width >= 48
        assert resizer.max_size == 80 - 48 - 1

        # Focus moves cleanly between tool_list and search_input without adding input border
        assert tool_list.has_focus
        assert tool_list.region.right == catalog_pane.region.right
        assert not search_bar.has_focus_within
        await pilot.press("up")
        await pilot.pause()
        assert search_input.has_focus
        assert search_bar.has_focus_within
        assert search_input.styles.border_top[0] in ("", "none")
        assert search_input.styles.border_left[0] in ("", "none")
        assert search_bar.region.height == 3

        await pilot.press("down")
        await pilot.pause()
        assert tool_list.has_focus
        assert not search_bar.has_focus_within

    app_wide = CyGuideApp(db_path=":memory:")
    async with app_wide.run_test(size=(160, 42)) as pilot:
        await app_wide.push_screen("tool_browser")
        await pilot.pause()

        screen = app_wide.screen
        assert isinstance(screen, ToolBrowserScreen)
        assert screen.has_class("wide")

        search_bar = screen.query_one("#search_bar", Horizontal)
        search_input = screen.query_one("#search_input", Input)
        workspace = screen.query_one("#browser_workspace", Horizontal)
        catalog_pane = screen.query_one("#tool_catalog_pane")
        resizer = screen.query_one("#browser_sidebar_resizer")
        inspector_pane = screen.query_one(ToolInspectorPane)

        # 160x42: search stays in the sidebar
        assert search_bar.region.height == 3
        assert search_input.region.height == 1
        assert catalog_pane.region.contains_region(search_bar.region)
        assert search_bar.region.right < inspector_pane.region.x
        assert workspace.region.right == inspector_pane.region.right == 160
        assert resizer.region.x == catalog_pane.region.right
        assert inspector_pane.region.x == resizer.region.right
        assert inspector_pane.query_one("#inspector_desc_scroll").region.width > 88
        await pilot.press("slash")
        assert search_input.has_focus and search_input.value == "/"
        search_input.value = "gobuster"
        await pilot.pause()
        assert not inspector_pane.query_one("#inspector_recipes_card").display
