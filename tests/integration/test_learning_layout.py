"""Hermetic integration tests for LearningModeScreen lifecycle, focus, and responsive layout."""

import pytest
from textual.widgets import Static, TabbedContent, TextArea

from cyguide.ui.dialogs import ShortcutsDialog
from cyguide.ui.screens.learning import LearningModeScreen
from cyguide.ui.screens.tool_browser import ToolBrowserScreen

pytestmark = [pytest.mark.proof, pytest.mark.asyncio]


def _is_effectively_visible(widget) -> bool:
    return (
        widget is not None
        and widget.is_on_screen
        and widget.screen.region.overlaps(widget.region)
        and all(node.display for node in widget.ancestors_with_self)
    )


async def _open_learning(pilot, app) -> LearningModeScreen:
    """Enter the first lesson through the same keys as a learner."""
    await pilot.press("l", "enter")
    await pilot.pause()
    assert isinstance(app.screen, LearningModeScreen)
    return app.screen


async def test_first_open_wide_focus_and_hints(launched_app):
    """First open at wide focuses a visible control and hides collapsed hints."""
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        screen = await _open_learning(pilot, app)
        config = screen.query_one("#lesson_config_pane")
        copilot = screen.query_one("#learning_copilot_pane")
        hints = screen.query_one("#collapsed_pane_hints", Static)

        assert config.display and not config.has_class("collapsed")
        assert copilot.display and not copilot.has_class("hidden_sidebar")
        assert not hints.display
        assert _is_effectively_visible(screen.focused)
        assert screen.focused.id == "recipe_list"


async def test_first_open_80x24_collapses_tutor_and_keeps_footer_legible(launched_app):
    """First open at 80x24 collapses Tutor first, shows key hints, and keeps Back in footer."""
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        screen = await _open_learning(pilot, app)
        config = screen.query_one("#lesson_config_pane")
        copilot = screen.query_one("#learning_copilot_pane")
        center = screen.query_one("#lesson_execution_pane")
        hints = screen.query_one("#collapsed_pane_hints", Static)

        assert config.display and not config.has_class("collapsed")
        assert not copilot.display and copilot.has_class("hidden_sidebar")
        assert center.region.width >= 40
        assert hints.display
        hint_text = str(hints.render())
        assert "Ctrl+I" in hint_text
        assert "Ctrl+N" in hint_text
        assert _is_effectively_visible(screen.focused)
        assert screen.focused.id == "recipe_list"

        rendered = app.export_screenshot()
        for label in ("Back", "Help", "Config", "Tutor", "Notes"):
            assert label in rendered


async def test_wide_to_80x24_collapses_tutor_first_even_after_using_tutor(launched_app):
    """Using Ctrl+I at wide must not prevent Tutor from collapsing first when shrinking to 80x24."""
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        screen = await _open_learning(pilot, app)
        await pilot.press("ctrl+i")
        await pilot.pause()
        assert screen.focused is screen.query_one("#chat_input", TextArea)

        await pilot.resize_terminal(80, 24)
        await pilot.pause()

        config = screen.query_one("#lesson_config_pane")
        copilot = screen.query_one("#learning_copilot_pane")
        center = screen.query_one("#lesson_execution_pane")

        assert config.display and not config.has_class("collapsed")
        assert not copilot.display and copilot.has_class("hidden_sidebar")
        assert center.region.width >= 40
        # Focus must move out of the collapsed Tutor pane onto a visible control.
        assert _is_effectively_visible(screen.focused)


async def test_ctrl_i_and_ctrl_n_reveal_and_focus_even_compact(launched_app):
    """Ctrl+I and Ctrl+N reveal Tutor/Notes and focus the right input even when compact."""
    app = launched_app
    app.save_settings({"learning_copilot_width": 28})
    async with app.run_test(size=(80, 24)) as pilot:
        screen = await _open_learning(pilot, app)
        copilot = screen.query_one("#learning_copilot_pane")
        config = screen.query_one("#lesson_config_pane")
        tabs = screen.query_one("#copilot_tabs", TabbedContent)
        hints = screen.query_one("#collapsed_pane_hints", Static)

        assert not copilot.display

        # Ctrl+I reveals Tutor in compact mode (< 36 cols) and focuses #chat_input
        await pilot.press("ctrl+i")
        await pilot.pause()
        assert copilot.display and not copilot.has_class("hidden_sidebar")
        assert not config.display and config.has_class("collapsed")
        assert copilot.region.width < 36
        assert tabs.active == "copilot_tab_ai"
        assert screen.focused is screen.query_one("#chat_input", TextArea)
        assert hints.display
        assert "Ctrl+B" in str(hints.render())

        # Ctrl+N switches to Notes and focuses #learning_scratchpad_textarea
        await pilot.press("ctrl+n")
        await pilot.pause()
        assert copilot.display
        assert tabs.active == "copilot_tab_notes"
        assert screen.focused is screen.query_one("#learning_scratchpad_textarea", TextArea)

        # Hide copilot with Ctrl+Alt+B, then Ctrl+N directly reveals Notes and focuses textarea
        await pilot.press("ctrl+alt+b")
        await pilot.pause()
        assert not copilot.display
        assert _is_effectively_visible(screen.focused)

        await pilot.press("ctrl+n")
        await pilot.pause()
        assert copilot.display
        assert tabs.active == "copilot_tab_notes"
        assert screen.focused is screen.query_one("#learning_scratchpad_textarea", TextArea)


async def test_manual_pane_choices_persist_and_widening_restores_widths(launched_app):
    """Manual hide/show persists across resize; widening restores preferred widths."""
    app = launched_app
    app.save_settings({"learning_sidebar_width": 36, "learning_copilot_width": 48})
    async with app.run_test(size=(132, 42)) as pilot:
        screen = await _open_learning(pilot, app)
        config = screen.query_one("#lesson_config_pane")
        copilot = screen.query_one("#learning_copilot_pane")

        assert int(config.styles.width.value) == 36
        assert int(copilot.styles.width.value) == 48

        # Shrink to 80x24 (Tutor auto-collapses, Config stays within budget) and widen back
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert not copilot.display

        await pilot.resize_terminal(132, 42)
        await pilot.pause()
        assert config.display and copilot.display
        assert int(config.styles.width.value) == 36
        assert int(copilot.styles.width.value) == 48

        # Manually hide Tutor via Ctrl+Alt+B, shrink to 80x24, widen back -> stays hidden
        await pilot.press("ctrl+alt+b")
        await pilot.pause()
        assert not copilot.display
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        await pilot.resize_terminal(132, 42)
        await pilot.pause()
        assert config.display and int(config.styles.width.value) == 36
        assert not copilot.display and copilot.has_class("hidden_sidebar")


async def test_help_return_restores_focus_or_falls_back_if_collapsed(launched_app):
    """Returning from F1 Help restores focus, or moves to visible control if pane collapsed."""
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        screen = await _open_learning(pilot, app)
        await pilot.press("ctrl+i")
        await pilot.pause()
        assert screen.focused is screen.query_one("#chat_input", TextArea)

        # Open F1 Help and dismiss with Esc -> focus returns to #chat_input
        await pilot.press("f1")
        await pilot.pause()
        assert isinstance(app.screen, ShortcutsDialog)

        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is screen
        assert screen.focused is screen.query_one("#chat_input", TextArea)

        # Open F1 Help, shrink to 80x24 while Help is open, dismiss -> Tutor collapsed, focus visible
        app._last_shortcuts_toggle_time = 0.0
        await pilot.press("f1")
        await pilot.pause()
        assert isinstance(app.screen, ShortcutsDialog)
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is screen
        assert not screen.query_one("#learning_copilot_pane").display
        assert _is_effectively_visible(screen.focused)


async def test_hidden_pane_cannot_hold_focus_when_too_narrow(launched_app):
    """Ctrl+I / Ctrl+N at < 67 cols must not focus a hidden input."""
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        screen = await _open_learning(pilot, app)
        await pilot.resize_terminal(55, 24)
        await pilot.pause()
        assert not screen.query_one("#lesson_config_pane").display
        assert not screen.query_one("#learning_copilot_pane").display
        assert _is_effectively_visible(screen.focused)

        await pilot.press("ctrl+i")
        await pilot.pause()
        assert not screen.query_one("#learning_copilot_pane").display
        assert _is_effectively_visible(screen.focused)
        assert screen.focused.id != "chat_input"

        await pilot.press("ctrl+n")
        await pilot.pause()
        assert not screen.query_one("#learning_copilot_pane").display
        assert _is_effectively_visible(screen.focused)
        assert screen.focused.id != "learning_scratchpad_textarea"


async def test_minimum_40x16_and_below_supported_size_escape_recovery(launched_app):
    """40x16 still permits reading; smaller sizes show recovery message and Esc returns to Tools."""
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        screen = await _open_learning(pilot, app)
        await pilot.resize_terminal(40, 16)
        await pilot.pause()

        warning = screen.query_one("#learning_size_warning", Static)
        assert "Tutor" in app.export_screenshot()
        assert not warning.display
        assert screen.query_one("#learning_layout").display
        assert _is_effectively_visible(screen.focused)

        await pilot.resize_terminal(35, 12)
        await pilot.pause()

        assert warning.display
        assert "Esc" in str(warning.render())
        assert not screen.query_one("#learning_layout").display

        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, ToolBrowserScreen)


async def test_learning_scrollbars_hug_pane_corners(launched_app):
    """Middle and Tutor scrollbars flush to the pane corner instead of inset by container padding."""
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        screen = await _open_learning(pilot, app)
        resizer = screen.query_one("#learning_copilot_resizer")

        for tab_id, scroll_id in (
            ("tab_recipes", "#recipes_scroll"),
            ("tab_output", "#raw_output_terminal"),
            ("tab_theory", "#theory_scroll"),
        ):
            screen.query_one("#learning_tabs", TabbedContent).active = tab_id
            await pilot.pause()
            scroller = screen.query_one(scroll_id)
            assert scroller.region.right == resizer.region.x
            assert scroller.content_region.right == scroller.region.right
            assert scroller.content_region.bottom == scroller.region.bottom

        expl = screen.query_one("#explanation_scroll")
        assert expl.content_region.right == expl.region.right
        assert expl.content_region.bottom == expl.region.bottom

        notes = screen.query_one("#learning_scratchpad_textarea")
        assert notes.content_region.right == notes.region.right
        assert notes.content_region.bottom == notes.region.bottom

        sidebar_resizer = screen.query_one("#learning_sidebar_resizer")
        recipe_list = screen.query_one("#recipe_list")
        assert recipe_list.region.right == sidebar_resizer.region.x
        assert recipe_list.content_region.right == recipe_list.region.right

        await pilot.click("#toggle_graph_btn")
        await pilot.pause()
        graph_browser = screen.query_one("#learning_entity_browser")
        assert graph_browser.region.right == sidebar_resizer.region.x
        assert graph_browser.content_region.right == graph_browser.region.right
        assert graph_browser.content_region.bottom == graph_browser.region.bottom
