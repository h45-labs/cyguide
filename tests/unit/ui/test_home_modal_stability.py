"""Tests for HomeScreen and DashboardScreen modal stability (no background clears/refreshes)."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from textual.widgets import ListView, Switch

from cyguide.app import CyGuideApp
from cyguide.ui.dialogs import ShortcutsDialog
from cyguide.ui.screens.config_modal import ConfigModal
from cyguide.ui.screens.learner_home import HomeScreen
from cyguide.ui.screens.tool_health_modal import ToolHealthModal

pytestmark = pytest.mark.asyncio


async def _wait_for_screen(pilot, screen_cls, max_steps: int = 20) -> None:
    for _ in range(max_steps):
        if isinstance(pilot.app.screen, screen_cls) and pilot.app.screen.is_mounted:
            await pilot.pause(0.05)
            return
        await pilot.pause(0.05)
    raise AssertionError(
        f"Expected screen {screen_cls.__name__}, got {type(pilot.app.screen).__name__}"
    )


async def test_home_screen_modal_roundtrips_preserve_widgets(tmp_path, monkeypatch):
    monkeypatch.setenv("CYGUIDE_DATA_DIR", str(tmp_path))
    app = CyGuideApp(db_path=":memory:", data_dir=str(tmp_path), chooser_enabled=True)

    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.pause(0.1)
        home = app.screen
        assert isinstance(home, HomeScreen)

        recipes_list = home.query_one("#home_recipes_list", ListView)
        recent_list = home.query_one("#home_recent_list", ListView)
        initial_rows = list(recipes_list.children)
        assert len(initial_rows) > 0

        clear_targets: list[str] = []

        orig_list_clear = ListView.clear

        async def spy_list_clear(self_lv: ListView):
            if self_lv is recipes_list or self_lv is recent_list:
                clear_targets.append(self_lv.id or "")
            return await orig_list_clear(self_lv)

        monkeypatch.setattr(ListView, "clear", spy_list_clear)

        # 1. Command Palette -> Tool Health -> Escape
        await pilot.press("ctrl+p")
        await pilot.pause(0.05)
        await pilot.press(*"Tool Health", "enter")
        await _wait_for_screen(pilot, ToolHealthModal)
        await pilot.press("escape")
        await _wait_for_screen(pilot, HomeScreen)

        # 2. Command Palette -> Config -> Escape
        await pilot.press("ctrl+p")
        await pilot.pause(0.05)
        await pilot.press(*"Config", "enter")
        await _wait_for_screen(pilot, ConfigModal)
        await pilot.press("escape")
        await _wait_for_screen(pilot, HomeScreen)

        # 3. F1 ShortcutsDialog -> Escape
        await pilot.press("f1")
        await _wait_for_screen(pilot, ShortcutsDialog)
        await pilot.press("escape")
        await _wait_for_screen(pilot, HomeScreen)

        assert clear_targets == []
        assert list(recipes_list.children) == initial_rows


async def test_config_modal_non_tool_non_db_save_skips_reload_and_refresh(tmp_path, monkeypatch):
    monkeypatch.setenv("CYGUIDE_DATA_DIR", str(tmp_path))
    app = CyGuideApp(db_path=":memory:", data_dir=str(tmp_path), chooser_enabled=True)

    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.pause(0.1)
        home = app.screen
        assert isinstance(home, HomeScreen)
        recipes_list = home.query_one("#home_recipes_list", ListView)
        initial_rows = list(recipes_list.children)

        clear_targets: list[str] = []
        orig_list_clear = ListView.clear

        async def spy_list_clear(self_lv: ListView):
            if self_lv is recipes_list:
                clear_targets.append(self_lv.id or "")
            return await orig_list_clear(self_lv)

        monkeypatch.setattr(ListView, "clear", spy_list_clear)

        with patch.object(app, "reload_registry", wraps=app.reload_registry) as reload_spy:
            app.action_show_config()
            await _wait_for_screen(pilot, ConfigModal)
            modal = app.screen
            assert isinstance(modal, ConfigModal)

            ollama_switch = modal.query_one("#cfg_use_ollama", Switch)
            ollama_switch.value = not ollama_switch.value
            worker = modal.save_and_apply()
            await worker.wait()

            await pilot.press("escape")
            await _wait_for_screen(pilot, HomeScreen)

            assert reload_spy.call_count == 0
            assert clear_targets == []
            assert list(recipes_list.children) == initial_rows


async def test_tools_dir_change_and_practice_return_refresh_home(tmp_path, monkeypatch):
    monkeypatch.setenv("CYGUIDE_DATA_DIR", str(tmp_path))
    custom_tools = tmp_path / "custom_tools"
    custom_tools.mkdir()

    app = CyGuideApp(db_path=":memory:", data_dir=str(tmp_path), chooser_enabled=True)

    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.pause(0.1)
        home = app.screen
        assert isinstance(home, HomeScreen)

        # 1. Changing tools_dir in ConfigModal reloads registry and refreshes HomeScreen
        with patch.object(app, "reload_registry", wraps=app.reload_registry) as reload_spy:
            app.action_show_config(focus_target="tools_dir")
            await _wait_for_screen(pilot, ConfigModal)
            modal = app.screen
            assert isinstance(modal, ConfigModal)

            from textual.widgets import Input

            modal.query_one("#cfg_tools_dir", Input).value = str(custom_tools)
            worker = modal.save_and_apply()
            await worker.wait()

            await pilot.press("escape")
            await _wait_for_screen(pilot, HomeScreen)
            await pilot.pause(0.05)

            assert reload_spy.call_count == 1
            assert app.tools_dir == str(custom_tools)

        # 2. Navigating to Practice, creating a session, and returning refreshes HomeScreen
        await pilot.press("p")
        await pilot.pause(0.1)
        assert app.screen is not home

        ws_id = await app.workspaces.create_workspace("Stability WS")
        await app.workspaces.create_session(ws_id, "Stability Session")

        await pilot.press("escape")
        await _wait_for_screen(pilot, HomeScreen)
        await pilot.pause(0.05)

        assert any(item.title == "Stability Session" for item in home._recent_items)
