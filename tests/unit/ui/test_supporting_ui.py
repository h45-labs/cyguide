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
@pytest.mark.parametrize("size", [(80, 24), (132, 42)])
async def test_command_palette_search_empty_config_and_dismiss(tmp_path, size):
    """Command palette supports search, no-matches feedback, Config launch, and Esc dismiss."""
    app = CyGuideApp(db_path=str(tmp_path / "palette.db"))
    async with app.run_test(size=size) as pilot:
        await pilot.pause()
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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "screen_name",
    ["home", "dashboard", "tool_browser", "learning_mode", "power_mode"],
)
async def test_command_palette_esc_restores_focus_across_screens(tmp_path, screen_name):
    """Dismissing Command Palette with Esc restores focus on every main screen."""
    app = CyGuideApp(db_path=str(tmp_path / f"focus_{screen_name}.db"))
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.pause()
        if screen_name != "home":
            await app.push_screen(screen_name)
            await pilot.pause(0.1)

        before_screen = app.screen
        before_focus = before_screen.focused

        await pilot.press("ctrl+p")
        await pilot.pause()
        assert isinstance(app.screen, CyGuideCommandPalette)

        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is before_screen
        assert app.screen.focused is before_focus


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(80, 24), (132, 42)])
async def test_help_dialog_header_shortcuts_scroll_and_focus_restore(tmp_path, size):
    """Help dialog shows updated shortcuts, scrolls, and restores focus on Esc."""
    assert "Ctrl+Shift+C" not in SHORTCUTS_MD

    app = CyGuideApp(db_path=str(tmp_path / "help.db"))
    async with app.run_test(size=size) as pilot:
        await pilot.pause()
        before_focus = app.screen.focused

        await pilot.press("f1")
        await pilot.pause()
        assert isinstance(app.screen, ShortcutsDialog)

        header_title = app.screen.query_one("#shortcuts_header_title", Label)
        assert "Help" in str(header_title.content)
        dialog = app.screen.query_one("#shortcuts_dialog")
        close_btn = app.screen.query_one("#close_shortcuts")
        assert close_btn.has_class("action-compact")
        assert close_btn.size.height == 1
        assert close_btn.region.bottom <= dialog.region.bottom

        scroll = app.screen.query_one("#shortcuts_scroll", VerticalScroll)
        initial_y = scroll.scroll_y
        await pilot.press("pagedown")
        await pilot.pause()
        assert scroll.scroll_y >= initial_y

        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, ShortcutsDialog)
        assert app.screen.focused is before_focus


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(80, 24), (132, 42)])
async def test_tool_health_modal_details_navigation_and_focus_restore(tmp_path, size):
    """Tool Health shows recovery hints for missing tools, ready state, and restores focus."""
    sample_health = {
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
    app = CyGuideApp(db_path=str(tmp_path / "health.db"))
    with patch.object(app, "check_and_update_tool_health", return_value=sample_health):
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            before_focus = app.screen.focused

            app.action_show_tool_health()
            await pilot.pause(0.1)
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


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(80, 24), (132, 42)])
async def test_tool_health_modal_size_stability_across_navigation(tmp_path, size):
    """Tool Health modal keeps identical card/list/detail/button geometry across scrolling."""
    sample_health = {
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

    app = CyGuideApp(db_path=str(tmp_path / "health_stability.db"))
    with patch.object(app, "check_and_update_tool_health", return_value=sample_health):
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            app.action_show_tool_health()
            await pilot.pause(0.1)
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

            # Re-apply health dynamically and verify geometry stays identical
            await modal.apply_health(sample_health)
            await pilot.pause()
            assert card.region.size == baseline_card_size
            assert list_container.region.size == baseline_list_size
            assert detail.region.size == baseline_detail_size
            assert close_btn.region == baseline_close_region

            # Rapid Down navigation across all 13 tools (ready, missing, error, long hints)
            for _ in range(len(sample_health) - 1):
                await pilot.press("down")
                await pilot.pause()
                assert card.region.size == baseline_card_size
                assert list_container.region.size == baseline_list_size
                assert detail.region.size == baseline_detail_size
                assert close_btn.region == baseline_close_region
                assert detail_scroll.scroll_y == 0

            # Rapid Up navigation back to top
            for _ in range(len(sample_health) - 1):
                await pilot.press("up")
                await pilot.pause()
                assert card.region.size == baseline_card_size
                assert list_container.region.size == baseline_list_size
                assert detail.region.size == baseline_detail_size
                assert close_btn.region == baseline_close_region
                assert detail_scroll.scroll_y == 0
