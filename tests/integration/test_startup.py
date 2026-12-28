"""Exercise the real CLI launch and both routes back to Home."""

import pytest
from textual.app import App
from textual.widgets import Button

from cyguide.cli import main


@pytest.fixture
def launched_app(monkeypatch, tmp_path):
    monkeypatch.setenv("CYGUIDE_DATA_DIR", str(tmp_path))
    launches = []
    monkeypatch.setattr(App, "run", lambda app: launches.append(app))
    assert main([]) == 0
    (app,) = launches
    return app


pytestmark = [pytest.mark.proof, pytest.mark.asyncio]


async def test_choose_learn_and_return_through_catalogue(launched_app):
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        assert "Welcome" in app.export_screenshot()
        assert app.screen.query_one("#home_learn_btn", Button).has_focus
        await pilot.press("enter")
        assert app.screen is app.get_screen("tool_browser")
        await pilot.press("enter")
        assert app.screen is app.get_screen("learning_mode")
        await pilot.press("escape")
        assert app.screen is app.get_screen("tool_browser")
        await pilot.press("escape")
        assert app.screen is app.get_screen("home")
        await pilot.press("q")
        assert not app.is_running


async def test_practice_returns_home_without_crossing_into_learn(launched_app):
    app = launched_app
    async with app.run_test(size=(120, 34)) as pilot:
        await pilot.press("right", "enter")
        assert app.screen is app.get_screen("dashboard")
        await pilot.press("ctrl+l")
        assert app.screen is app.get_screen("dashboard")
        assert "ctrl+l" not in app.screen.active_bindings
        await pilot.press("ctrl+n", "escape")
        assert app.screen is app.get_screen("dashboard")
        await pilot.press("escape")
        assert app.screen is app.get_screen("home")
        await pilot.press("l")
        assert app.screen is app.get_screen("tool_browser")
        await pilot.press("escape", "p", "q")
        assert not app.is_running


async def test_buttons_are_clickable_in_small_terminal(launched_app):
    app = launched_app
    async with app.run_test(size=(40, 16)) as pilot:
        for button, target in (("practice", "dashboard"), ("learn", "tool_browser")):
            assert await pilot.click(f"#home_{button}_btn")
            assert app.screen is app.get_screen(target)
            await pilot.press("escape")
            assert app.screen is app.get_screen("home")


async def test_home_remembers_only_personal_destinations(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        assert "NAVIGATION" in app.export_screenshot()
        await pilot.press("ctrl+b")
        assert "NAVIGATION" not in app.export_screenshot()
        await pilot.press("l", "enter")
        tool = app.learning_mode_tool
        await pilot.press("escape", "escape")
        assert app.screen.query_one("#home_resume_btn", Button).has_focus
        await pilot.press("enter")
        assert app.screen is app.get_screen("learning_mode")
        assert app.learning_mode_tool == tool
        await pilot.press("escape", "escape")
        assert app.screen is app.get_screen("home")
        assert "NAVIGATION" not in app.export_screenshot()


async def test_home_navigation_and_category_filter(launched_app):
    from textual.widgets import Input, ListView

    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        assert await pilot.click("#nav_learn_item")
        assert app.screen is app.get_screen("tool_browser")
        await pilot.press("escape")
        categories = home.query_one("#home_recipes_list", ListView)
        categories.focus()
        await pilot.press("down", "enter")
        assert app.screen is app.get_screen("tool_browser")
        assert (
            app.screen.query_one("#search_input", Input).value == app.home_history.recipes()[1][0]
        )
        assert app.screen.query_one("#tool_list", ListView).children
        await pilot.press("escape", "l")
        assert app.screen.query_one("#search_input", Input).value == ""


async def test_home_resumes_only_active_personal_sessions(launched_app):
    from cyguide.app import CyGuideApp

    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        workspace = await app.workspaces.create_workspace("Personal Labs")
        session = await app.workspaces.create_session(workspace, "First session")
        other = await app.workspaces.create_session(workspace, "Archived session")
        await app.workspaces.close_session(other)
        await pilot.press("p", "escape")
        assert "Archived" not in app.export_screenshot()
        assert "Created" in app.export_screenshot()
        await pilot.press("enter")
        assert app.screen is app.get_screen("power_mode")
        assert app.selected_session_id == session
        assert list(app.settings["home_opened"]) == [f"Practice/{session}"]

    restarted = CyGuideApp(data_dir=app.data_dir, chooser_enabled=True)
    async with restarted.run_test(size=(40, 16)) as pilot:
        assert "Resume" in restarted.export_screenshot()
        assert "opened" in restarted.export_screenshot()
        await restarted.workspaces.close_session(session)
        await pilot.press("enter")
        assert restarted.screen is restarted.get_screen("home")
        assert "Welcome" in restarted.export_screenshot()


async def test_demo_flag_and_mock_controls_are_absent(launched_app):
    with pytest.raises(SystemExit):
        main(["--demo"])

    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        assert not home.query("#home_institution_btn")
        assert not home.query("#nav_institutions_item")
        await pilot.press("f6", "i")
        assert app.screen is home
        screenshot = app.export_screenshot()
        assert "Atlas" not in screenshot
        assert "MOCKUP" not in screenshot
        assert "Preview" not in screenshot


async def test_home_sidebar_settings_help_and_responsive_layout(launched_app):
    from cyguide.ui.dialogs import ShortcutsDialog
    from cyguide.ui.screens.config_modal import ConfigModal

    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        assert await pilot.click("#nav_settings_item")
        assert isinstance(app.screen, ConfigModal)
        await pilot.press("escape")
        assert app.screen is home

        assert await pilot.click("#nav_help_item")
        assert isinstance(app.screen, ShortcutsDialog)
        help_shot = app.export_screenshot()
        assert "F6" not in help_shot
        assert "institutional" not in help_shot.lower()
        await pilot.press("escape")
        assert app.screen is home

        await pilot.resize_terminal(68, 24)
        assert home.query_one("#home_sidebar").has_class("hidden")
        assert home.query_one("#home_secondary_row").has_class("stacked")
        assert home.query_one("#home_header").region.height == 3

        await pilot.resize_terminal(132, 42)
        assert not home.query_one("#home_sidebar").has_class("hidden")
        assert not home.query_one("#home_secondary_row").has_class("stacked")
        assert home.query_one("#home_header").region.height == 3


async def test_home_recent_view_all_and_browse_all(launched_app):
    from textual.widgets import ListView

    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        workspace = await app.workspaces.create_workspace("Personal Labs")
        for idx in range(6):
            await app.workspaces.create_session(workspace, f"Session {idx + 1}")
        await pilot.press("p", "escape")

        recent_list = app.screen.query_one("#home_recent_list", ListView)
        view_all_btn = app.screen.query_one("#home_view_all_btn", Button)
        assert not view_all_btn.has_class("hidden")
        assert len(recent_list.children) == 5

        assert await pilot.click("#home_view_all_btn")
        assert len(recent_list.children) == 6
        assert await pilot.click("#home_view_all_btn")
        assert len(recent_list.children) == 5

        assert await pilot.click("#home_browse_all_btn")
        assert app.screen is app.get_screen("tool_browser")
