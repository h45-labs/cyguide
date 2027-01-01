"""Learning Mode reading paths through the ordinary keyboard interface."""

import pytest
from textual.widgets import ListView, TabbedContent

pytestmark = [pytest.mark.proof, pytest.mark.asyncio]


async def test_lesson_without_recipes_offers_offline_reading(launched_app):
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l", *"rustscan", "enter")
        screen = app.screen
        assert screen.active_tool == "rustscan"
        message = screen.query_one("#recipes_empty_state")
        assert "Theory" in str(message.render())
        assert "Ctrl+Left" in str(message.render())
        assert screen.query_one("#recipes_scroll").region.contains_region(message.region)
        await pilot.press("ctrl+left")
        assert screen.query_one("#learning_tabs", TabbedContent).active == "tab_theory"
        assert not screen.query("#copy_theory_btn")
        assert not screen.query("#tab_theory .pane_toolbar")
        tab_theory = screen.query_one("#tab_theory")
        theory_scroll = screen.query_one("#theory_scroll")
        theory_view = screen.query_one("#theory_markdown_view")
        assert theory_scroll.region.y == tab_theory.region.y
        assert theory_view.content_region.y == theory_scroll.region.y
        assert theory_view.content_region.x == theory_scroll.region.x + 2
        assert theory_view.region.bottom - theory_view.content_region.bottom == 1
        await pilot.press("escape")
        assert app.screen is app.get_screen("tool_browser")


async def test_reading_selection_is_visible_across_resize(launched_app):
    async with launched_app.run_test(size=(132, 42)) as pilot:
        await pilot.press("l", "enter")
        screen = launched_app.screen
        sidebar = screen.query_one("#recipe_list", ListView)
        assert sidebar.has_focus
        assert screen.query_one("#study_card_0").has_class("selected")
        await pilot.press(*(["down"] * 6), "enter")
        for width, height in [(80, 24), (132, 42)]:
            await pilot.resize_terminal(width, height)
            await pilot.pause()
            assert sidebar.index == 6
            selected = screen.query_one("#study_card_6.selected")
            assert screen.query_one("#recipes_scroll").region.overlaps(selected.region)
            assert sidebar.region.contains_region(sidebar.highlighted_child.region)


async def test_tutor_does_not_claim_a_cloud_connection_without_a_model(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        app.cloud_keys = []
        app.use_ollama = False
        app.reload_explainer()
        await pilot.press("l", "enter")
        badge = app.screen.query_one("#copilot_model_badge")
        assert "No model" in str(badge.render())
        assert app.screen.query_one("#recipes_scroll").display
        await pilot.press("ctrl+n")
        assert app.focused.id == "learning_scratchpad_textarea"
