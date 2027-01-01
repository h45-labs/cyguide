"""Hermetic integration tests for LearningModeScreen lifecycle, focus, and responsive layout."""

import pytest
from textual.widgets import Static, TabbedContent, Tabs, TextArea

from cyguide.ui.dialogs import ShortcutsDialog
from cyguide.ui.screens.learning import LearningModeScreen
from cyguide.ui.screens.tool_browser import ToolBrowserScreen
from cyguide.ui.widgets import ResizeHandle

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


async def _assert_copilot_edges_flush(pilot, screen: LearningModeScreen) -> None:
    """Verify Tutor header controls and overflowing scrollbars sit flush against the pane edge."""
    copilot = screen.query_one("#learning_copilot_pane")
    tabs = screen.query_one("#copilot_tabs", TabbedContent)
    tabs.active = "copilot_tab_ai"
    await pilot.pause()

    toggle_btn = screen.query_one("#toggle_ai_explanation_btn")
    assert _is_effectively_visible(toggle_btn)
    assert toggle_btn.region.right == copilot.region.right

    screen.query_one("#explanation_text", Static).update(
        "\n".join(f"Line {i}: long overflowing tutor transcript content." for i in range(80))
    )
    await pilot.pause()

    expl = screen.query_one("#explanation_scroll")
    assert expl.max_scroll_y > 0
    assert expl.region.right == copilot.region.right
    assert expl.content_region.right == expl.region.right
    assert expl.content_region.bottom == expl.region.bottom
    assert _is_effectively_visible(expl.vertical_scrollbar)
    assert expl.vertical_scrollbar.region.width >= 1
    assert expl.vertical_scrollbar.region.right == copilot.region.right

    tabs.active = "copilot_tab_notes"
    await pilot.pause()

    notes = screen.query_one("#learning_scratchpad_textarea", TextArea)
    assert _is_effectively_visible(notes)
    notes.load_text("\n".join(f"Note line {i}: overflowing scratchpad entry." for i in range(80)))
    await pilot.pause()

    assert notes.max_scroll_y > 0
    assert notes.region.right == copilot.region.right
    assert notes.content_region.right == notes.region.right
    assert notes.content_region.bottom == notes.region.bottom
    assert _is_effectively_visible(notes.vertical_scrollbar)
    assert notes.vertical_scrollbar.region.width >= 1
    assert notes.vertical_scrollbar.region.right == copilot.region.right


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

        await _assert_copilot_edges_flush(pilot, screen)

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


async def test_learning_copilot_flush_at_compact_width(launched_app):
    """Compact Tutor pane (< 36 cols) keeps header toggle and overflowing scrollbars flush."""
    app = launched_app
    app.save_settings({"learning_copilot_width": 28})
    async with app.run_test(size=(80, 24)) as pilot:
        screen = await _open_learning(pilot, app)
        await pilot.press("ctrl+i")
        await pilot.pause()

        copilot = screen.query_one("#learning_copilot_pane")
        assert copilot.display and not copilot.has_class("hidden_sidebar")
        assert copilot.region.width < 36

        await _assert_copilot_edges_flush(pilot, screen)


def _strip_cells(strip, x0: int, x1: int) -> list[tuple[str, str | None, str | None]]:
    """Return per-column (char, fg, bg) tuples for a rendered strip slice."""
    cells: list[tuple[str, str | None, str | None]] = []
    for seg in strip.crop(x0, x1):
        fg = seg.style.color.name if seg.style and seg.style.color else None
        bg = seg.style.bgcolor.name if seg.style and seg.style.bgcolor else None
        for ch in seg.text:
            cells.append((ch, fg, bg))
    return cells


def _assert_copilot_header_divider(
    screen: LearningModeScreen, *, check_transcript_bg: bool = True
) -> None:
    """Assert the Tutor/Notes underline row is continuous and matches transcript background."""
    copilot = screen.query_one("#learning_copilot_pane")
    tabs = screen.query_one("#copilot_tabs Tabs", Tabs)
    active_tab = tabs.query_one("Tab.-active")
    toggle_btn = screen.query_one("#toggle_ai_explanation_btn")

    assert toggle_btn.region.y == tabs.region.y
    assert toggle_btn.region.right == copilot.region.right

    strips = screen._compositor.render_strips()
    divider_y = tabs.region.y + 1
    divider_cells = _strip_cells(strips[divider_y], copilot.region.x, copilot.region.right)
    assert len(divider_cells) == copilot.region.width
    assert all(ch in {"━", "╸", "╺"} for ch, _, _ in divider_cells)

    # Continuous divider under the AI toggle through the right edge.
    toggle_start = toggle_btn.region.x - copilot.region.x
    assert all(ch == "━" for ch, _, _ in divider_cells[toggle_start:])

    active_start = active_tab.content_region.x - copilot.region.x
    active_end = active_tab.content_region.right - copilot.region.x
    active_fgs = {fg for _, fg, _ in divider_cells[active_start:active_end]}
    neutral_fgs = {
        fg for idx, (_, fg, _) in enumerate(divider_cells) if not (active_start <= idx < active_end)
    }
    assert len(active_fgs) == 1
    assert len(neutral_fgs) == 1
    assert active_fgs != neutral_fgs

    divider_bgs = {bg for _, _, bg in divider_cells}
    assert len(divider_bgs) == 1

    if screen.app.ansi_color:
        assert active_fgs == {"#38bdf8"}
        assert neutral_fgs == {"#222229"}
        assert divider_bgs == {"#0f0f13"}

    if check_transcript_bg:
        below_cells = _strip_cells(strips[divider_y + 1], copilot.region.x, copilot.region.right)
        below_bgs = {bg for _, _, bg in below_cells}
        assert len(below_bgs) == 1
        assert divider_bgs == below_bgs


async def test_copilot_header_divider_continuous_and_matches_transcript_bg(launched_app):
    """Tutor/Notes divider spans under AI toggle with uniform bg matching the transcript row."""
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        screen = await _open_learning(pilot, app)
        _assert_copilot_header_divider(screen, check_transcript_bg=True)

        # Focusing inside the copilot pane must not recolor the divider background.
        await pilot.press("ctrl+i")
        await pilot.pause()
        _assert_copilot_header_divider(screen, check_transcript_bg=True)

        # Switching to Notes keeps the divider continuous and single-toned outside the indicator.
        await pilot.press("ctrl+n")
        await pilot.pause()
        _assert_copilot_header_divider(screen, check_transcript_bg=False)


def _assert_resizer_glyphs(
    screen: LearningModeScreen, resizer: ResizeHandle, expected_char: str
) -> None:
    """Assert a visible 1-cell resizer renders the expected edge-aligned glyph on every row."""
    assert _is_effectively_visible(resizer)
    assert resizer.region.width == 1
    assert resizer.char == expected_char

    strips = screen._compositor.render_strips()
    for y in range(resizer.region.y, resizer.region.bottom):
        cells = _strip_cells(strips[y], resizer.region.x, resizer.region.right)
        assert len(cells) == 1
        assert cells[0][0] == expected_char


async def test_learning_resizers_edge_aligned_and_adjacent(launched_app):
    """Left config and right Tutor resizers render edge-aligned glyphs flush with their panes."""
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        screen = await _open_learning(pilot, app)
        config = screen.query_one("#lesson_config_pane")
        center = screen.query_one("#lesson_execution_pane")
        copilot = screen.query_one("#learning_copilot_pane")
        sidebar_resizer = screen.query_one("#learning_sidebar_resizer", ResizeHandle)
        copilot_resizer = screen.query_one("#learning_copilot_resizer", ResizeHandle)

        assert config.region.right == sidebar_resizer.region.x
        assert sidebar_resizer.region.right == center.region.x
        assert center.region.right == copilot_resizer.region.x
        assert copilot_resizer.region.right == copilot.region.x

        _assert_resizer_glyphs(screen, sidebar_resizer, "▏")
        _assert_resizer_glyphs(screen, copilot_resizer, "▕")

        # Compact 80x24: Config resizer stays edge-aligned while Tutor resizer collapses.
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert not copilot_resizer.display
        assert config.region.right == sidebar_resizer.region.x
        assert sidebar_resizer.region.right == center.region.x
        _assert_resizer_glyphs(screen, sidebar_resizer, "▏")

        # Revealing Tutor at 80x24 collapses Config and keeps Tutor resizer edge-aligned.
        await pilot.press("ctrl+i")
        await pilot.pause()
        assert not sidebar_resizer.display
        assert center.region.right == copilot_resizer.region.x
        assert copilot_resizer.region.right == copilot.region.x
        _assert_resizer_glyphs(screen, copilot_resizer, "▕")
