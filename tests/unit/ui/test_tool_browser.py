"""Unit tests for the Learn catalogue."""

import pytest
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Input, Label, ListView, Static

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
async def test_tool_browser_ordering_search_focus_and_layout():
    """Verify canonical ordering, split layout, search filtering, focus keys, and right-arrow launch."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await app.push_screen("tool_browser")
        await pilot.pause()

        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        assert not screen.query("#open-courses")

        tool_list = screen.query_one("#tool_list", ListView)
        assert len(tool_list.children) > 0

        # 1. Deterministic canonical ordering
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

        assert categories_found == CANONICAL_CATEGORIES
        for cat, expected_tools in CANONICAL_TOOL_ORDER.items():
            assert tools_by_category[cat] == expected_tools

        # 2. Split layout & inspector live update
        catalog_pane = screen.query_one("#tool_catalog_pane")
        inspector_pane = screen.query_one(ToolInspectorPane)
        search_input = screen.query_one("#search_input", Input)
        assert catalog_pane is not None
        assert inspector_pane is not None
        assert tool_list.has_focus
        assert not search_input.has_focus

        preview = inspector_pane.query_one("#inspector_desc_scroll", VerticalScroll)
        assert preview.query_one("#inspector_recipes_card").display
        assert (
            preview.query_one("#inspector_desc_text").region.bottom
            <= preview.query_one("#inspector_recipes_card").region.y
        )

        assert inspector_pane.active_tool == "nmap"
        assert len(inspector_pane.query(".inspector_recipe_row")) == 7
        desc_text = inspector_pane.query_one("#inspector_desc_text", Static)
        assert "RFC 793" not in str(desc_text.content)

        manifest = app.registry.get_tool("nmap")["manifest"]
        orig_summary = manifest.meta.one_line_summary
        manifest.meta.one_line_summary = "Updated lesson"
        await inspector_pane.show_tool("nmap", manifest)
        assert "Updated lesson" in str(desc_text.content)
        manifest.meta.one_line_summary = orig_summary

        # 3. Search filtering & empty state
        search_input.value = "gobuster"
        await pilot.pause()
        assert inspector_pane.active_tool == "gobuster"
        assert not inspector_pane.query_one("#inspector_recipes_card").display
        assert len(inspector_pane.query(".inspector_recipe_row")) == 0
        tool_items = screen.query(ToolListItem)
        assert len(tool_items) == 1
        assert tool_items[0].tool_name == "gobuster"
        assert str(screen.query_one("#browser_stats_badge").render()) == "1 tool"

        search_input.value = "-sV"
        await pilot.pause()
        assert inspector_pane.active_tool == "nmap"

        search_input.value = "nonexistent_query_xyz"
        await pilot.pause()
        assert inspector_pane.active_tool is None
        assert str(screen.query_one("#browser_stats_badge").render()) == "0 tools"
        empty_label = screen.query_one(".no_tools_found")
        assert "nonexistent_query_xyz" in str(empty_label.render())
        assert "clear" in str(inspector_pane.query_one("#inspector_desc_text").render()).lower()
        assert len(screen.query(ToolListItem)) == 0

        # 4. Focus keys, Tab to inspector/action, and no unintended launches
        search_input.value = ""
        await pilot.pause()
        search_input.focus()
        await pilot.press("right")
        await pilot.pause()
        assert app.screen is screen

        search_input.value = "nmap"
        search_input.cursor_position = len(search_input.value)
        await pilot.pause()
        await pilot.press("left", "backspace", "a")
        await pilot.pause()
        assert search_input.value == "nmap"
        assert app.screen is screen

        visited_ids = set()
        for _ in range(10):
            await pilot.press("tab")
            await pilot.pause()
            if screen.focused and screen.focused.id:
                visited_ids.add(screen.focused.id)
        assert "inspector_desc_scroll" in visited_ids
        assert "open-courses" not in visited_ids

        preview.focus()
        await pilot.press("up", "right", "enter", "space")
        await pilot.pause()
        assert app.screen is screen
        assert preview.has_focus

        # 5. Clear search, arrow down to whois, and right arrow launches learning mode
        search_input.value = ""
        await pilot.pause()
        tool_list.focus()
        await pilot.pause()
        await pilot.press("down")
        await pilot.pause()
        assert tool_list.has_focus
        assert inspector_pane.active_tool == "whois"
        assert len(inspector_pane.query(".inspector_recipe_row")) == 3
        assert "Updated lesson" not in str(desc_text.content)

        await pilot.press("right")
        await pilot.pause()
        assert app.learning_mode_tool == "whois"
        assert app.screen.__class__.__name__ in ("LearningModeScreen", "LearningScreen")


@pytest.mark.asyncio
async def test_tool_browser_launch_type_to_search_and_stale_guard():
    """Verify stale search guard, Start Lesson button, and type-to-search Enter launch."""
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

        # 1. Zero-match query and empty list Enter/Right must not launch stale tool
        search_input.focus()
        search_input.value = "nonexistent_query_xyz"
        await pilot.press("enter")
        await pilot.pause()
        assert app.screen is screen
        assert inspector_pane.active_tool is None
        assert str(screen.query_one("#browser_stats_badge").render()) == "0 tools"

        tool_list.focus()
        await pilot.press("enter")
        await pilot.press("right")
        await pilot.pause()
        assert app.screen is screen

        # 2. Rapid query change followed by Enter launches the new match (whois)
        search_input.focus()
        search_input.value = "gobuster"
        search_input.value = "whois"
        await pilot.press("enter")
        await pilot.pause()
        assert app.learning_mode_tool == "whois"
        assert app.screen.__class__.__name__ in ("LearningModeScreen", "LearningScreen")

        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is screen

        # 3. Click Start Lesson button on nmap
        search_input.value = "nmap"
        await pilot.pause()
        assert inspector_pane.active_tool == "nmap"
        inspector_pane.query_one("#start_lesson_btn", Button).press()
        await pilot.pause()
        assert app.learning_mode_tool == "nmap"
        assert (
            app.screen.name == "learning_mode"
            or app.screen.__class__.__name__ == "LearningModeScreen"
        )

        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is screen

        # 4. Type-to-search from list ("/" literal, then "who" + Enter)
        search_input.value = ""
        await pilot.pause()
        tool_list.focus()
        await pilot.press("down")
        await pilot.pause()
        assert tool_list.has_focus

        await pilot.press("slash")
        await pilot.pause()
        assert search_input.has_focus and search_input.value == "/"

        await pilot.press("ctrl+u", "down", "w", "h", "o")
        await pilot.pause()
        assert search_input.value == "who"
        assert inspector_pane.active_tool == "whois"

        await pilot.press("enter")
        await pilot.pause()
        assert app.learning_mode_tool == "whois"
        assert (
            app.screen.name == "learning_mode"
            or app.screen.__class__.__name__ == "LearningModeScreen"
        )


@pytest.mark.asyncio
async def test_tool_browser_escape_resume_and_category_filtering():
    """Verify category filtering, Help roundtrip, single Esc exit, and fresh resume."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(140, 35)) as pilot:
        await pilot.pause()

        # 1. Open category from Home (before tool_browser is mounted)
        app.open_recipe_category("Web Enumeration")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        assert screen.query_one("#search_input", Input).value == "Web Enumeration"
        assert [item.tool_name for item in screen.query(ToolListItem)] == [
            "gobuster",
            "ffuf",
            "http_probe",
        ]
        assert str(screen.query_one("#browser_stats_badge").render()) == "3 tools"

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
        assert [item.tool_name for item in screen.query(ToolListItem)] == [
            "nikto",
            "searchsploit",
            "nuclei",
            "sqlmap",
        ]

        # 4. Single escape exits directly to dashboard and fresh resume preserves highlight
        search_input = screen.query_one("#search_input", Input)
        inspector_pane = screen.query_one(ToolInspectorPane)
        search_input.value = "nuclei"
        await pilot.pause()
        assert inspector_pane.active_tool == "nuclei"

        await pilot.press("escape")
        await pilot.pause()
        assert app.screen.__class__.__name__ in ("DashboardScreen", "HomeScreen")

        await app.switch_screen("tool_browser")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, ToolBrowserScreen)
        assert screen.query_one("#search_input", Input).value == ""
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

        nmap_recipes = app.registry.get_tool("nmap")["manifest"].learning.recipes
        for recipe in nmap_recipes:
            app.dashboard_service.toggle_recipe_complete("nmap", recipe.name)
        app.dashboard_service.toggle_recipe_complete("gobuster", "Gobuster B")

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

        label_xs = {item.query_one(".tool_name_label").region.x for item in items.values()}
        assert len(label_xs) == 1

        listing = screen.query_one("#tool_list", ListView)
        scrollbar = listing.vertical_scrollbar
        assert scrollbar.display
        assert (
            scrollbar.region.right
            == listing.region.right
            == screen.query_one("#tool_catalog_pane").region.right
        )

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

        tool_items = [item.tool_name for item in screen.query(ToolListItem)]
        assert len(tool_items) == len(set(tool_items))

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
async def test_tool_browser_search_bar_flat_layout_and_alignment():
    """Verify single-line full-width search field layout, focus rails, and alignment at 80x24 and 160x42."""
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

        # Resize to 160x42: wide layout keeps search in the sidebar
        await pilot.resize_terminal(160, 42)
        await pilot.pause()
        assert screen.has_class("wide")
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
