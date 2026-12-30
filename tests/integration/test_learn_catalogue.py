"""Keyboard and layout proofs for the Learn catalogue."""

import pytest
from textual.widgets import Input, ListView

pytestmark = [pytest.mark.proof, pytest.mark.asyncio]


async def test_catalogue_resize_preserves_search_and_recovery(launched_app):
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l", "w", "h", "o", "down")
        screen = app.screen
        listing = screen.query_one("#tool_list", ListView)
        search = screen.query_one("#search_input", Input)
        assert listing.highlighted_child.tool_name == "whois"
        for width, height in [(79, 24), (80, 23), (40, 16)]:
            await pilot.resize_terminal(width, height)
            await pilot.pause()
            assert "80" in str(screen.query_one("#catalogue_minimum").render())
            assert not screen.query_one("#browser_container").display
            await pilot.press("enter")
            assert app.screen is screen
        for width in (80, 109, 110, 132):
            await pilot.resize_terminal(width, 24 if width < 132 else 42)
            await pilot.pause()
            assert listing.has_focus
            assert search.value == "who"
            assert listing.highlighted_child.tool_name == "whois"
            assert listing.region.contains_region(listing.highlighted_child.region)
            assert screen.region.contains_region(screen.query_one("#start_lesson_btn").region)
        await pilot.resize_terminal(40, 16)
        await pilot.press("escape")
        assert app.screen is app.get_screen("home")


async def test_jump_between_categories_and_keep_selection_in_view(launched_app):
    async with launched_app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l")
        screen = launched_app.screen
        listing = screen.query_one("#tool_list", ListView)
        first = listing.highlighted_child
        await pilot.press("ctrl+down")
        await pilot.pause()
        second = listing.highlighted_child
        assert second.manifest.meta.category != first.manifest.meta.category
        assert listing.region.contains_region(second.region)
        assert screen.inspector.active_tool == second.tool_name
        await pilot.press("ctrl+up")
        await pilot.pause()
        assert listing.highlighted_child is first
        assert listing.region.contains_region(first.region)


async def test_help_restores_catalogue_reading_position(launched_app):
    async with launched_app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l", "tab", "down")
        screen = launched_app.screen
        overview = screen.query_one("#inspector_desc_scroll")
        await pilot.pause()
        assert overview.has_focus
        position = overview.scroll_y
        assert position > 0
        await pilot.press("f1")
        assert launched_app.screen is not screen
        await pilot.press("escape")
        await pilot.pause()
        assert launched_app.screen is screen
        assert overview.has_focus
        assert overview.scroll_y == position


async def test_no_matches_fit_and_cannot_open_an_old_selection(launched_app):
    async with launched_app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l", "z", "z", "z", "z", "enter")
        screen = launched_app.screen
        assert screen is launched_app.get_screen("tool_browser")
        hint = screen.query_one(".no_tools_found")
        assert hint.parent.region.contains_region(hint.region)
        assert not screen.query_one("#inspector_action_bar").display
        await pilot.press("down", "right", "enter")
        assert launched_app.screen is screen
        await pilot.press("up", "ctrl+u")
        await pilot.pause()
        assert screen.query_one("#tool_list", ListView).highlighted_child is not None
        assert screen.query_one("#inspector_action_bar").display
