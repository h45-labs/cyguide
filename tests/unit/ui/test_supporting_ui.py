"""Tests for #63 supporting UI refinements: Command Palette, Help, and Tool Health."""

from unittest.mock import patch

import pytest
from textual.command import CommandList
from textual.containers import VerticalScroll
from textual.widgets import Label, ListView, Static

from cyguide.app import CyGuideApp, CyGuideCommandInput, CyGuideCommandPalette
from cyguide.coordination.diagnostics import INSTALLATION_HINTS
from cyguide.ui.dialogs import SHORTCUTS_MD, ShortcutsDialog
from cyguide.ui.screens.config_modal import ConfigModal
from cyguide.ui.screens.tool_health_modal import ToolHealthModal


@pytest.mark.asyncio
async def test_command_palette_search_empty_config_and_dismiss():
    """Command palette supports search, no-matches feedback, Config launch, and Esc dismiss."""
    app = CyGuideApp(db_path=":memory:")

    async def _assert_palette_flow(pilot):
        opener_focus = app.screen.focused

        await pilot.press("ctrl+p")
        await pilot.pause()
        assert isinstance(app.screen, CyGuideCommandPalette)

        empty_label = app.screen.query_one("#palette_empty_label", Label)
        assert empty_label.has_class("hidden")

        # Search for non-existent command -> shows empty state
        cmd_input = app.screen.query_one(CyGuideCommandInput)
        cmd_input.value = "zzzznonexistent"
        await pilot.pause(0.15)
        assert not empty_label.has_class("hidden")
        assert app.screen.query_one(CommandList).option_count == 0

        # Clear search -> hides empty state and restores commands
        cmd_input.value = ""
        await pilot.pause(0.15)
        assert empty_label.has_class("hidden")
        cmd_list = app.screen.query_one(CommandList)
        assert cmd_list.option_count >= 6

        palette_container = app.screen.query_one("#--container")
        baseline_palette_size = palette_container.region.size
        for _ in range(cmd_list.option_count):
            await pilot.press("down")
            await pilot.pause()
            assert palette_container.region.size == baseline_palette_size
        for _ in range(cmd_list.option_count):
            await pilot.press("up")
            await pilot.pause()
            assert palette_container.region.size == baseline_palette_size

        # Search for Config and invoke it
        cmd_input.value = "Config"
        await pilot.pause(0.15)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ConfigModal)

        # Esc from ConfigModal returns to opener screen with focus restored
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, ConfigModal)
        assert app.screen.focused is opener_focus

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        await _assert_palette_flow(pilot)

        await pilot.resize_terminal(132, 42)
        await pilot.pause()
        await _assert_palette_flow(pilot)


@pytest.mark.asyncio
async def test_command_palette_esc_restores_focus_across_screens():
    """Dismissing Command Palette with Esc restores focus on every main screen."""
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.pause()
        for screen_name in ("home", "dashboard", "tool_browser", "learning_mode", "power_mode"):
            if screen_name != "home":
                await app.push_screen(screen_name)
                await pilot.pause()

            before_screen = app.screen
            before_focus = before_screen.focused

            await pilot.press("ctrl+p")
            await pilot.pause()
            assert isinstance(app.screen, CyGuideCommandPalette)

            await pilot.press("escape")
            await pilot.pause()
            assert app.screen is before_screen
            assert app.screen.focused is before_focus

            if screen_name != "home":
                await app.pop_screen()
                await pilot.pause()


@pytest.mark.asyncio
async def test_tool_health_modal_details_navigation_and_size_stability():
    """Tool Health shows recovery hints, ready state, focus restore, and stable geometry."""
    two_tool_health = {
        "nmap": {
            "healthy": False,
            "status": "missing",
            "message": "Not installed",
            "binary": None,
        },
        "whois": {
            "healthy": True,
            "status": "ok",
            "message": "OK",
            "binary": "/usr/bin/whois",
        },
    }
    thirteen_tool_health = {
        "amass": {"healthy": True, "status": "ok", "message": "OK", "binary": "/usr/bin/amass"},
        "curl": {"healthy": True, "status": "ok", "message": "OK", "binary": "/usr/bin/curl"},
        "dnspython": {
            "healthy": False,
            "status": "missing",
            "message": "Not installed",
            "binary": None,
        },
        "ffuf": {"healthy": False, "status": "missing", "message": "Not installed", "binary": None},
        "gobuster": {
            "healthy": False,
            "status": "missing",
            "message": "Not installed",
            "binary": None,
        },
        "hydra": {
            "healthy": False,
            "status": "error",
            "message": "Adapter failed to load",
            "hint": "Check adapter manifest and permissions.",
            "binary": None,
        },
        "nikto": {"healthy": True, "status": "ok", "message": "OK", "binary": "/usr/bin/nikto"},
        "nmap": {"healthy": False, "status": "missing", "message": "Not installed", "binary": None},
        "nuclei": {
            "healthy": False,
            "status": "missing",
            "message": "Not installed",
            "binary": None,
        },
        "searchsploit": {
            "healthy": False,
            "status": "missing",
            "message": "Not installed",
            "binary": None,
        },
        "sqlmap": {"healthy": True, "status": "ok", "message": "OK", "binary": "/usr/bin/sqlmap"},
        "subfinder": {
            "healthy": False,
            "status": "missing",
            "message": "Not installed",
            "binary": None,
        },
        "whois": {"healthy": True, "status": "ok", "message": "OK", "binary": "/usr/bin/whois"},
    }

    app = CyGuideApp(db_path=":memory:")

    async def _assert_details_and_focus(pilot):
        before_focus = app.screen.focused
        app.action_show_tool_health()
        await pilot.pause()
        assert isinstance(app.screen, ToolHealthModal)

        header_title = app.screen.query_one("#tool_health_header_title", Label)
        assert "◆" not in str(header_title.content)
        assert "Tool Health" in str(header_title.content)

        items = app.screen.query_one("#tool_health_items", ListView)
        assert items.index == 0

        detail_title = app.screen.query_one("#tool_health_detail_title", Label)
        recovery_hint = app.screen.query_one("#tool_health_recovery_hint", Static)
        assert "nmap" in str(detail_title.content)
        assert "Not found on PATH" in str(detail_title.content)
        assert INSTALLATION_HINTS["nmap"] in str(recovery_hint.content)

        # Move down to whois (ready tool)
        await pilot.press("down")
        await pilot.pause()
        assert "whois" in str(detail_title.content)
        assert "Ready" in str(detail_title.content)
        assert "live execution are available" in str(recovery_hint.content)

        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, ToolHealthModal)
        assert app.screen.focused is before_focus

    async def _assert_geometry_stability(pilot, health_data):
        app.action_show_tool_health()
        await pilot.pause()
        assert isinstance(app.screen, ToolHealthModal)

        modal = app.screen
        card = modal.query_one("#tool_health_card")
        list_container = modal.query_one("#tool_health_list_container")
        detail = modal.query_one("#tool_health_detail")
        detail_scroll = modal.query_one("#tool_health_detail_scroll", VerticalScroll)
        close_btn = modal.query_one("#close_btn")

        baseline_card_size = card.region.size
        baseline_list_size = list_container.region.size
        baseline_detail_size = detail.region.size
        baseline_close_region = close_btn.region

        assert baseline_close_region.bottom <= card.region.bottom

        await modal.apply_health(health_data)
        await pilot.pause()
        assert card.region.size == baseline_card_size
        assert list_container.region.size == baseline_list_size
        assert detail.region.size == baseline_detail_size
        assert close_btn.region == baseline_close_region

        for _ in range(len(health_data) - 1):
            await pilot.press("down")
            await pilot.pause()
            assert card.region.size == baseline_card_size
            assert list_container.region.size == baseline_list_size
            assert detail.region.size == baseline_detail_size
            assert close_btn.region == baseline_close_region
            assert detail_scroll.scroll_y == 0

        for _ in range(len(health_data) - 1):
            await pilot.press("up")
            await pilot.pause()
            assert card.region.size == baseline_card_size
            assert list_container.region.size == baseline_list_size
            assert detail.region.size == baseline_detail_size
            assert close_btn.region == baseline_close_region
            assert detail_scroll.scroll_y == 0

        await pilot.press("escape")
        await pilot.pause()

    with patch.object(app, "check_and_update_tool_health", return_value=two_tool_health):
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await _assert_details_and_focus(pilot)

            await pilot.resize_terminal(132, 42)
            await pilot.pause()
            await _assert_details_and_focus(pilot)

            with patch.object(
                app, "check_and_update_tool_health", return_value=thirteen_tool_health
            ):
                await _assert_geometry_stability(pilot, thirteen_tool_health)
                await pilot.resize_terminal(80, 24)
                await pilot.pause()
                await _assert_geometry_stability(pilot, thirteen_tool_health)


@pytest.mark.asyncio
async def test_help_and_narrow_40x16_modals_recovery_resize_and_esc():
    """Help dialog shortcuts/scroll and 40x16 narrow recovery for Config, Help, and Palette."""
    assert "Ctrl+Shift+C" not in SHORTCUTS_MD

    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        opener_screen = app.screen
        opener_focus = opener_screen.focused

        # 1. ShortcutsDialog at 132x42 and 80x24 -> scroll, close button, 40x16 recovery & Esc
        await pilot.resize_terminal(132, 42)
        await pilot.pause()
        await pilot.press("f1")
        await pilot.pause()
        assert isinstance(app.screen, ShortcutsDialog)
        dialog = app.screen
        assert "Help" in str(dialog.query_one("#shortcuts_header_title", Label).content)
        close_btn = dialog.query_one("#close_shortcuts")
        assert close_btn.has_class("action-compact")
        assert close_btn.size.height == 1
        assert close_btn.region.bottom <= dialog.query_one("#shortcuts_dialog").region.bottom

        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        min_label = dialog.query_one("#shortcuts_minimum", Label)
        assert not min_label.display
        scroll = dialog.query_one("#shortcuts_scroll", VerticalScroll)
        assert scroll.has_focus
        initial_y = scroll.scroll_y
        await pilot.press("pagedown")
        await pilot.pause()
        assert scroll.scroll_y >= initial_y

        # Shrink ShortcutsDialog to 40x16 -> minimum message shown, content/footer hidden
        await pilot.resize_terminal(40, 16)
        await pilot.pause()
        assert dialog.has_class("too-small")
        assert min_label.display
        min_text = str(min_label.render())
        assert "80 × 24" in min_text
        assert "Esc" in min_text
        assert not dialog.query_one("#shortcuts_header_row").display
        assert not dialog.query_one("#shortcuts_scroll").display
        assert not dialog.query_one(".dialog_buttons").display
        assert dialog.query_one("#close_shortcuts").region.height == 0
        assert dialog.focused is None

        await pilot.press("tab")
        await pilot.pause()
        assert dialog.focused is None

        # Resize back to 80x24 -> restores normal content and focus
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert not dialog.has_class("too-small")
        assert not min_label.display
        assert dialog.query_one("#shortcuts_scroll").display
        assert dialog.query_one("#shortcuts_scroll").has_focus

        # Shrink to 40x16 and dismiss with Esc -> restores opener focus
        await pilot.resize_terminal(40, 16)
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is opener_screen
        assert app.screen.focused is opener_focus

        # 2. ConfigModal at 80x24 -> 40x16 -> 80x24 -> 40x16 -> Esc
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        app.action_show_config()
        await pilot.pause()
        assert isinstance(app.screen, ConfigModal)
        modal = app.screen

        cfg_min = modal.query_one("#config_minimum", Label)
        assert not cfg_min.display
        assert modal.query_one("#config_tabs").display
        assert modal.query_one("#config_btn_row").display
        assert modal.focused is not None

        await pilot.resize_terminal(40, 16)
        await pilot.pause()
        assert modal.has_class("too-small")
        assert cfg_min.display
        assert "80 × 24" in str(cfg_min.render())
        assert "Esc" in str(cfg_min.render())
        assert not modal.query_one("#config_header_row").display
        assert not modal.query_one("#config_tabs").display
        assert not modal.query_one("#config_btn_row").display
        assert modal.focused is None

        await pilot.press("tab")
        await pilot.pause()
        assert modal.focused is None

        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert not modal.has_class("too-small")
        assert not cfg_min.display
        assert modal.query_one("#config_tabs").display
        assert modal.query_one("#config_btn_row").display
        assert modal.focused is not None
        assert modal.focused.display

        await pilot.resize_terminal(40, 16)
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is opener_screen
        assert app.screen.focused is opener_focus

        # 3. CyGuideCommandPalette at 80x24 -> 40x16 -> 80x24 -> 40x16 -> Esc
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        await pilot.press("ctrl+p")
        await pilot.pause()
        assert isinstance(app.screen, CyGuideCommandPalette)
        palette = app.screen

        pal_min = palette.query_one("#palette_minimum", Label)
        assert not pal_min.display
        assert palette.query_one(CyGuideCommandInput).has_focus

        await pilot.resize_terminal(40, 16)
        await pilot.pause()
        assert palette.has_class("too-small")
        assert pal_min.display
        assert "80 × 24" in str(pal_min.render())
        assert "Esc" in str(pal_min.render())
        assert not palette.query_one("#palette_header_row").display
        assert not palette.query_one("#--input").display
        assert not palette.query_one("#--results").display
        assert palette.focused is None

        await pilot.press("tab", "down", "right", "enter")
        await pilot.pause()
        assert app.screen is palette
        assert palette.focused is None

        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert not palette.has_class("too-small")
        assert not pal_min.display
        assert palette.query_one("#--input").display
        assert palette.query_one("#--results").display
        assert palette.query_one(CyGuideCommandInput).has_focus

        await pilot.resize_terminal(40, 16)
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is opener_screen
        assert app.screen.focused is opener_focus

    # Direct launch at 40x16 for ConfigModal and CyGuideCommandPalette
    app2 = CyGuideApp(db_path=":memory:")
    async with app2.run_test(size=(40, 16)) as pilot:
        await pilot.pause()
        opener_screen = app2.screen
        opener_focus = opener_screen.focused

        app2.action_show_config()
        await pilot.pause()
        assert isinstance(app2.screen, ConfigModal)
        assert app2.screen.has_class("too-small")
        assert app2.screen.query_one("#config_minimum").display
        assert app2.screen.focused is None
        await pilot.press("escape")
        await pilot.pause()
        assert app2.screen is opener_screen
        assert app2.screen.focused is opener_focus

        await pilot.press("ctrl+p")
        await pilot.pause()
        assert isinstance(app2.screen, CyGuideCommandPalette)
        assert app2.screen.has_class("too-small")
        assert app2.screen.query_one("#palette_minimum").display
        assert app2.screen.focused is None
        await pilot.press("escape")
        await pilot.pause()
        assert app2.screen is opener_screen
        assert app2.screen.focused is opener_focus
