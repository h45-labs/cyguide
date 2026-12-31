"""Keyboard and layout checks for in-place F2 editing."""

import pytest
from ether.schemas.network import NetworkHost
from textual.widgets import Input, Tree

from cyguide.app import CyGuideApp

pytestmark = pytest.mark.asyncio


async def test_practice_rename_workspace_and_session_respects_archive(tmp_path):
    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.press("p")
        screen = app.screen
        ws = screen.selected_ws_id
        old = (await app.workspaces.get_workspace(ws))["name"]
        archived = await app.workspaces.create_session(ws, "Old")
        await app.workspaces.close_session(archived)
        active = await app.workspaces.create_session(ws, "Active")
        await screen.refresh_session_list()
        view = screen.query_one("#workspace_list")
        view.focus()
        await pilot.pause()
        region = view.highlighted_child.region
        await pilot.press("f2")
        editor = screen.query_one("#inline_rename", Input)
        assert app.screen is screen and editor.has_focus
        assert editor.region.y == region.y and editor.region.height == 1
        assert view.highlighted_child.region == region
        await pilot.press("backspace")
        assert editor.value == old[:-1]
        await pilot.press("escape")
        assert app.focused is view and (await app.workspaces.get_workspace(ws))["name"] == old
        await pilot.press("f2", "ctrl+u", *"Quick chat", "enter")
        assert (await app.workspaces.get_workspace(ws))["name"] == "Quick chat"
        await pilot.press("right", "f2")
        editor = screen.query_one("#inline_rename", Input)
        assert editor.value == "Active"
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert (
            editor.region.x
            == screen.query_one("#session_list").highlighted_child.name_label.region.x + 2
        )
        await pilot.press("ctrl+u", "enter")
        assert editor.has_focus
        await pilot.press(*"Old", "enter")
        assert editor.has_focus
        await pilot.press("ctrl+u", *"Revised", "enter")
        assert (await app.workspaces.get_session(active))["name"] == "Revised"
        await pilot.press("ctrl+h", "f2")
        assert screen.selected_session_id == archived
        assert not screen.query("#inline_rename")
        assert (await app.workspaces.get_session(archived))["name"] == "Old"
        assert (await app.workspaces.get_session(active))["name"] == "Revised"


async def test_power_rename_title_and_tree_alias_without_losing_draft(tmp_path):
    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("p")
        dashboard = app.screen
        sid = await app.workspaces.create_session(dashboard.selected_ws_id, "Study")
        await dashboard.refresh_session_list()
        await pilot.press("right", "enter")
        screen = app.screen
        await pilot.press(*"draft", "f2")
        editor = screen.query_one("#inline_rename", Input)
        assert editor.value == "Study" and editor.region.y == 0
        await pilot.press("backspace", "x", "enter")
        assert (await app.workspaces.get_session(sid))["name"] == "Studx"
        assert app.focused.id == "command_input" and app.focused.value == "> draft"

        host = NetworkHost.create(ip="192.0.2.1", hostname="local", source_action_id="fixture")
        await app.store.upsert_finding(sid, host)
        await screen.refresh_ui()
        tree = screen.query_one("#entity_browser", Tree)
        tree.focus()
        await pilot.pause()
        node = tree.root.children[0].children[0]
        tree.root.children[0].expand()
        await pilot.pause()
        tree.move_cursor(node)
        await pilot.pause()
        await pilot.press("f2")
        editor = screen.query_one("#inline_rename", Input)
        assert editor.region.y == tree.content_region.y + tree.cursor_line - tree.scroll_offset.y
        await pilot.press("ctrl+u", *"Alias", "enter")
        assert tree.has_focus
        assert "Alias" in str(tree.root.children[0].children[0].label)
        await pilot.press("escape")
        assert app.screen is dashboard
        assert "Studx" in str(dashboard.query_one("#session_title_text").render())
