"""Exercise the real CLI launch and both routes back to Home."""

import pytest
from textual.widgets import Button

from cyguide.cli import main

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
        await pilot.press("right", "right", "enter")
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
            app.screen.query_one("#search_input", Input).value
            == (await app.dashboard_service.snapshot()).categories[1][0]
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
        assert "RESUME" in restarted.export_screenshot()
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
        assert home.styles.border.top[0] in ("", "none")
        app_frame_border = home.query_one(".app-frame").styles.border
        assert app_frame_border.top[0] in ("", "none")
        assert app_frame_border.left[0] in ("", "none")
        assert app_frame_border.right[0] in ("", "none")
        assert app_frame_border.bottom[0] in ("", "none")
        assert await pilot.click("#nav_settings_item")
        assert isinstance(app.screen, ConfigModal)
        assert app.screen.styles.border.top[0] in ("", "none")
        assert "›_ CyGuide  /  Settings" in str(
            app.screen.query_one("#config_header_title").content
        )
        assert "[Esc]" in app.export_screenshot()
        sidebar_region = home.query_one("#home_sidebar").region
        hero_x = home.query_one("#home_hero_pane").region.x
        await pilot.resize_terminal(100, 42)
        await pilot.pause()
        assert home.query_one("#home_sidebar").region == sidebar_region
        assert home.query_one("#home_hero_pane").region.x == hero_x
        await pilot.press("escape")
        assert app.screen is home
        assert home.query_one("#home_sidebar").has_class("hidden")

        await pilot.resize_terminal(132, 42)
        await pilot.pause()
        assert await pilot.click("#nav_help_item")
        assert isinstance(app.screen, ShortcutsDialog)
        assert app.screen.styles.border.top[0] in ("", "none")
        help_shot = app.export_screenshot()
        assert "F6" not in help_shot
        assert "institutional" not in help_shot.lower()
        sidebar_region = home.query_one("#home_sidebar").region
        hero_x = home.query_one("#home_hero_pane").region.x
        await pilot.resize_terminal(100, 42)
        await pilot.pause()
        assert home.query_one("#home_sidebar").region == sidebar_region
        assert home.query_one("#home_hero_pane").region.x == hero_x
        await pilot.press("escape")
        assert app.screen is home
        assert home.query_one("#home_sidebar").has_class("hidden")

        await pilot.resize_terminal(68, 24)
        assert home.query_one("#home_sidebar").has_class("hidden")
        assert home.query_one("#home_secondary_row").has_class("stacked")
        assert home.query_one("#home_header").region.height == 3

        await pilot.resize_terminal(132, 42)
        assert not home.query_one("#home_sidebar").has_class("hidden")
        assert not home.query_one("#home_secondary_row").has_class("stacked")
        assert home.query_one("#home_header").region.height == 3


async def test_home_sidebar_application_items_visible_without_scrolling(launched_app):
    from textual.widgets import ListView

    app = launched_app
    async with app.run_test(size=(110, 34)) as pilot:
        home = app.screen
        for width, height in ((110, 34), (132, 36)):
            await pilot.resize_terminal(width, height)
            await pilot.pause()
            sidebar = home.query_one("#home_sidebar")
            nav_list = home.query_one("#home_nav_list", ListView)
            assert nav_list.scroll_y == 0
            for item_id in ("#nav_application_heading", "#nav_settings_item", "#nav_help_item"):
                item = home.query_one(item_id)
                assert nav_list.region.contains_region(item.region)
                assert sidebar.region.contains_region(item.region)


async def test_home_recent_all_items_and_browse_all(launched_app):
    from textual.widgets import ListView

    app = launched_app
    async with app.run_test(size=(132, 36)) as pilot:
        home = app.screen
        assert not home.query("#home_view_all_btn")
        for width, height in ((132, 36), (80, 24)):
            await pilot.resize_terminal(width, height)
            await pilot.pause()
            recipes_pane = home.query_one("#home_recipes_pane")
            recent_pane = home.query_one("#home_recent_pane")
            assert recipes_pane.region.height == recent_pane.region.height
            assert recipes_pane.styles.border.top[0] in ("", "none")
            assert recent_pane.styles.border.top[0] in ("", "none")

        workspace = await app.workspaces.create_workspace("Personal Labs")
        for idx in range(6):
            await app.workspaces.create_session(workspace, f"Session {idx + 1}")
        await pilot.press("p", "escape")
        await pilot.pause()

        recent_list = home.query_one("#home_recent_list", ListView)
        recipes_list = home.query_one("#home_recipes_list", ListView)
        viewport = home.query_one("#home_main_scroll")
        browse_btn = home.query_one("#home_browse_all_btn", Button)
        assert len(recent_list.children) == 6
        for width, height in ((132, 36), (80, 24)):
            await pilot.resize_terminal(width, height)
            await pilot.pause()
            recipes_pane = home.query_one("#home_recipes_pane")
            recent_pane = home.query_one("#home_recent_pane")
            assert recipes_pane.region.height == recent_pane.region.height
            assert recipes_pane.styles.border.top[0] in ("", "none")
            assert recent_pane.styles.border.top[0] in ("", "none")
            assert recipes_list.virtual_size.height <= recipes_list.region.height
            assert viewport.region.contains_region(browse_btn.region)

        assert await pilot.click("#home_browse_all_btn")
        assert app.screen is app.get_screen("tool_browser")


async def test_home_arrows_preserve_selection_and_skip_headings(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        await pilot.press("left", "up")
        assert home.focused.highlighted_child.id == "nav_help_item"
        await pilot.press("up", "up")
        assert home.focused.highlighted_child.id == "nav_practice_item"
        await pilot.press("up")
        assert home.focused.highlighted_child.id == "nav_courses_item"
        await pilot.press("down", "down", "enter", "escape")
        assert home.focused.highlighted_child.id == "nav_settings_item"
        await pilot.press("right", "right")
        assert home.focused.id == "home_courses_btn"
        await pilot.press("right")
        assert home.focused.id == "home_practice_btn"
        await pilot.press("left", "down", "down")
        assert home.focused.id == "home_recipes_list"
        assert home.focused.index == 1
        await pilot.press("left", "ctrl+b")
        assert home.focused.id == "home_recipes_list"
        await pilot.press("enter", "escape")
        assert home.focused.id == "home_recipes_list"
        assert home.focused.index == 1
        await pilot.resize_terminal(40, 16)
        await pilot.press("up", "up")
        assert home.focused.id == "home_learn_btn"


async def test_home_lists_and_live_practice_jobs(launched_app):
    from uuid import UUID, uuid4

    from ether.schemas.power import JobStatus, JobStatusEnum

    app = launched_app
    async with app.run_test(size=(110, 34)) as pilot:
        home = app.screen
        ws = await app.workspaces.create_workspace("Labs")
        first = await app.workspaces.create_session(ws, "First")
        second = await app.workspaces.create_session(ws, "Second")
        app.dashboard_service.record("Practice", first)
        await pilot.press("p", "escape", "down", "down", "right", "down")
        assert home.focused.id == "home_recent_list"
        assert home.focused.index == 1
        await pilot.press("left")
        assert home.focused.index == 1
        app.dashboard_service.record("Practice", second)
        await pilot.press("right", "f1", "escape")
        assert home.focused.id == "home_recent_list"
        assert home.focused.index == 0
        await pilot.resize_terminal(40, 16)
        await pilot.press("up")
        assert home.focused.id == "home_browse_all_btn"
        await pilot.press("down")
        assert home.focused.id == "home_recent_list"
        badge = home.query_one("#home_running_badge", Button)
        assert not badge.display
        job = JobStatus(
            job_id=uuid4(), session_id=UUID(first), tool_name="test", status=JobStatusEnum.RUNNING
        )
        app.power_facade.register_job(job)
        await pilot.pause()
        assert badge.display
        assert "›_ CyGuide" in str(home.query_one("#home_brand").content)
        assert home.query_one("#home_brand").region.width >= len("›_ CyGuide")
        await pilot.resize_terminal(80, 24)
        await pilot.press("up", "up")
        assert badge.has_focus
        app.power_facade.register_job(job.model_copy(update={"status": JobStatusEnum.DONE}))
        await pilot.pause()
        assert not badge.display
        assert home.focused.id == "home_resume_btn"
        app.power_facade.register_job(job)
        await pilot.pause()
        await pilot.press("up", "enter")
        assert app.screen is app.get_screen("power_mode")
        assert app.selected_session_id == first
        assert app.screen.focused.id == "power_job_list"


async def test_home_partial_data_keeps_practice_usable(launched_app, monkeypatch):
    app = launched_app
    async with app.run_test(size=(110, 34)) as pilot:
        ws = await app.workspaces.create_workspace("Labs")
        await app.workspaces.create_session(ws, "Available")

        def unavailable():
            raise RuntimeError("catalogue unavailable")

        await pilot.press("f1")
        monkeypatch.setattr(app.registry, "list_tools", unavailable)
        await pilot.press("escape")
        assert "Available" in app.export_screenshot()
        assert "unavailable" in app.export_screenshot()
        assert "—" in str(app.screen.query_one("#home_header_metrics").content)
        await pilot.press("down")
        assert app.screen.focused.id == "home_browse_all_btn"
        await pilot.press("enter")
        assert app.screen is app.get_screen("home")
        await pilot.press("right", "enter")
        assert app.screen is app.get_screen("power_mode")


async def test_home_sidebar_drag_keys_and_restore(launched_app):
    from textual.geometry import Region

    from cyguide import __version__
    from cyguide.app import CyGuideApp
    from cyguide.ui.presentation import build_sidebar_brand

    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        sidebar = app.screen.query_one("#home_sidebar")
        handle = app.screen.query_one("#home_sidebar_resizer")
        hero = app.screen.query_one("#home_hero_pane")
        recipes = app.screen.query_one("#home_recipes_pane")
        brand = app.screen.query_one("#home_sidebar_brand")
        assert hero.region.x == handle.region.right == recipes.region.x
        assert sidebar.region.width == 24
        await pilot.press("alt+right_square_bracket")
        assert sidebar.region.width == 28
        await pilot.press("ctrl+left_square_bracket")
        assert sidebar.region.width == 24
        await pilot.press("ctrl+left_square_bracket")
        assert sidebar.region.width == handle.min_size
        assert brand.content_region.width >= build_sidebar_brand(f"  v{__version__}").cell_len
        brand_lines = brand.render_lines(Region(0, 0, *brand.region.size))
        assert any(f"v{__version__}" in line.text for line in brand_lines)
        await pilot.press("alt+right_square_bracket")
        await pilot.mouse_down(handle, offset=(0, 4))
        await pilot.hover(offset=(40, 4))
        await pilot.mouse_up(offset=(40, 4))
        assert sidebar.region.width == 40
        assert app.settings["home_sidebar_width"] == 40
        await pilot.resize_terminal(110, 34)
        assert sidebar.region.width == 29
        assert app.screen.query_one("#home_content").region.width == 80
        await pilot.resize_terminal(80, 24)
        assert not handle.display
        await pilot.press("alt+left_square_bracket")
        await pilot.resize_terminal(132, 42)
        assert sidebar.region.width == 40
        await pilot.press("ctrl+b")
        assert not handle.display
        await pilot.press("ctrl+b")
        assert handle.display and sidebar.region.width == 40

    restarted = CyGuideApp(data_dir=app.data_dir, chooser_enabled=True)
    async with restarted.run_test(size=(132, 42)):
        assert restarted.screen.query_one("#home_sidebar").region.width == 40


async def test_rounded_controls_leave_border_cells_unpainted(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        ws = await app.workspaces.create_workspace("Personal")
        await app.workspaces.create_session(ws, "Study")
        await pilot.press("p", "escape")
        metrics = home.query_one("#home_header_metrics")
        assert metrics.display and metrics.styles.background.a == 0
        assert not metrics.styles.border.top[0]

        await pilot.press("down")
        for view in home.query("ListView"):
            if view.highlighted_child:
                assert bool(view.highlighted_child.styles.background.a) == view.has_focus
        await pilot.press("up")

        async def check_button(selector):
            button = app.screen.query_one(selector, Button)
            bounds = button.region
            focused = app.focused
            await pilot.hover(button)
            assert app.focused is focused
            assert button.styles.background.a == 0
            button.focus()
            await pilot.pause()
            assert button.styles.background.a == 0
            assert button.styles.background_tint.a == 0
            assert button.styles.border.top[0] == "round"
            assert button.region == bounds

        async def check_compact_button(selector):
            button = app.screen.query_one(selector, Button)
            bounds = button.region
            focused = app.focused
            await pilot.hover(button)
            assert app.focused is focused
            assert button.has_class("action-compact")
            button.focus()
            await pilot.pause()
            assert button.has_focus
            assert button.region.height == 1
            assert button.region == bounds

        for selector in ("#home_resume_btn", "#home_practice_btn", "#home_browse_all_btn"):
            await check_compact_button(selector)
        await pilot.press("p")
        await check_button(".enter_session_btn")
        await pilot.press("escape", "l")
        await check_compact_button("#start_lesson_btn")

        await pilot.press("escape", "s")
        save = app.screen.query_one("#cfg_save_btn", Button)
        save.focus()
        await pilot.pause()
        assert save.region.height == 1
        assert save.styles.text_style.underline
        assert save.styles.background.a == 1


async def test_settings_actions_are_reachable_without_horizontal_wrap(launched_app):
    from textual.geometry import Region

    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("s")
        settings = app.screen
        save = settings.query_one("#cfg_save_btn", Button)
        for tab in ("f2", "f3", "f4", "f5"):
            await pilot.press(tab)
            bar = settings.query_one("#config_btn_row")
            for button in bar.query(Button):
                assert bar.region.contains_region(button.region)
                line = button.render_lines(Region(0, 0, button.region.width, 1))[0]
                assert str(button.label) in line.text
        save.focus()
        await pilot.press("left")
        assert app.screen is settings and save.has_focus
        await pilot.press("right", "right", "right", "right")
        assert settings.focused.id == "cfg_reset_btn"
        await pilot.press("left", "left", "left")
        assert save.has_focus


async def test_home_single_primary_and_visible_metrics(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        assert [b.id for b in home.query("Button.action-primary") if b.display] == [
            "home_learn_btn"
        ]
        await pilot.press("l", "enter", "escape", "escape")
        assert [b.id for b in home.query("Button.action-primary") if b.display] == [
            "home_resume_btn"
        ]
        for size in [(132, 42), (80, 24), (40, 16)]:
            await pilot.resize_terminal(*size)
            counts = [
                w for w in home.query("#home_metrics_inline, #home_header_metrics") if w.display
            ]
            assert len(counts) == 1
            assert counts[0].region.height == 1
            assert "tools" in str(counts[0].content)


async def test_action_row_snapshots(launched_app):
    """Compare actual terminal cells, including spacing, without capturing learner data."""
    from pathlib import Path

    from textual.geometry import Region

    app = launched_app
    rows = []

    def capture(selector):
        bar = app.screen.query_one(selector)
        lines = [[" "] * bar.region.width for _ in range(bar.region.height)]
        for button in bar.query(Button):
            if not button.display:
                continue
            bounds = button.region
            assert bar.region.contains_region(bounds)
            x = bounds.x - bar.region.x
            for y, strip in enumerate(
                button.render_lines(Region(0, 0, bounds.width, bounds.height))
            ):
                lines[bounds.y - bar.region.y + y][x : x + bounds.width] = strip.text
        rows.append(f"{selector} at {app.size.width}×{app.size.height}")
        rows.extend("|" + "".join(line) + "|" for line in lines)

    async with app.run_test(size=(40, 16)) as pilot:
        for size in ((40, 16), (132, 42), (80, 24)):
            await pilot.resize_terminal(*size)
            await pilot.pause()
            capture("#home_hero_actions")
        await pilot.press("s", "f4")
        capture("#config_btn_row")
    actual = "\n".join(rows) + "\n"
    expected = Path(__file__).with_name("snapshots") / "actions.txt"
    assert actual == expected.read_text(encoding="utf-8")


async def test_home_keeps_running_status_separate_from_counts(launched_app):
    from uuid import UUID, uuid4

    from ether.schemas.power import JobStatus, JobStatusEnum
    from rich.cells import cell_len

    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        ws = await app.workspaces.create_workspace("Personal")
        await app.workspaces.create_session(ws, "Notes")
        session = await app.workspaces.create_session(ws, "Reading logs")
        await pilot.press("p", "escape")
        home = app.screen
        brand = home.query_one("#home_brand")
        badge = home.query_one("#home_running_badge", Button)
        app.power_facade.register_job(
            JobStatus(
                job_id=uuid4(),
                session_id=UUID(session),
                tool_name="test",
                status=JobStatusEnum.RUNNING,
            )
        )
        await pilot.pause()
        for width in (72, 79, 80, 109, 110, 132, 40):
            await pilot.resize_terminal(width, 16 if width == 40 else 24)
            await pilot.pause()
            assert badge.display and home.region.contains_region(badge.region)
            assert badge.content_region.width >= cell_len(str(badge.label))
            assert brand.content_region.width >= cell_len(str(brand.content))
            (counts,) = [
                w for w in home.query("#home_metrics_inline, #home_header_metrics") if w.display
            ]
            assert counts.region.height == 1
            assert counts.content_region.width >= cell_len(str(counts.content))
            if brand.region.y == counts.region.y:
                assert (
                    brand.content_region.x + cell_len(str(brand.content)) < counts.content_region.x
                )
            assert home.focused.id == "home_resume_btn"


async def test_restart_skips_missing_tool_and_reopens_practice_without_replay(
    tmp_path, formatter, monkeypatch
):
    from textual.widgets import Input

    from cyguide.app import CyGuideApp

    _, launch = formatter
    monkeypatch.setenv("ETHER_PLUGIN_TRUST_MODE", "dev")
    app = CyGuideApp(
        data_dir=str(tmp_path), tools_dir=str(tmp_path / "tools"), chooser_enabled=True
    )
    async with app.run_test(size=(80, 24)) as pilot:
        ws = await app.workspaces.create_workspace("Personal")
        session = await app.workspaces.create_session(ws, "Formatting exercise")
        await pilot.press("p", "escape", "enter")
        assert app.screen is app.get_screen("power_mode")
        field = app.screen.query_one("#command_input", Input)
        field.value = "> formatter --label example"
        await field.action_submit()
        await pilot.pause()
        await app.workers.wait_for_complete()
        (job,) = app.power_facade.get_session_active_jobs(session)
        task = app.power_facade.get_running_task(job.job_id)
        if task:
            await task
        launch.assert_awaited_once()
        await pilot.press("escape", "escape", "l", "enter")
        assert app.learning_mode_tool == "formatter"
        await pilot.press("escape", "escape")
        assert "formatter" in str(app.screen.query_one("#home_hero_title").content)

    empty = tmp_path / "empty"
    empty.mkdir()
    restarted = CyGuideApp(data_dir=str(tmp_path), tools_dir=str(empty), chooser_enabled=True)
    async with restarted.run_test(size=(80, 24)) as pilot:
        assert "Formatting exercise" in str(restarted.screen.query_one("#home_hero_title").content)
        assert restarted.focused.id == "home_resume_btn"
        await pilot.press("enter")
        assert restarted.screen is restarted.get_screen("power_mode")
        assert restarted.selected_session_id == session
        await restarted.workers.wait_for_complete()
        await pilot.press("escape", "escape")
        assert restarted.screen is restarted.get_screen("home")
        launch.assert_awaited_once()


async def test_home_lists_keep_actions_and_selected_row_in_view(launched_app):
    from textual.widgets import ListView

    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        workspace = await app.workspaces.create_workspace("Personal")
        for index in range(6):
            await app.workspaces.create_session(workspace, f"Notes {index} " + "長" * 24)
        await pilot.press("p", "escape")
        home = app.screen
        viewport = home.query_one("#home_main_scroll")
        button = home.query_one("#home_browse_all_btn", Button)
        assert viewport.region.contains_region(button.region)
        assert button.parent.region.contains_region(button.region)
        await pilot.press("right", "right", "right", "down", "down", "down", "down", "down")
        recent = home.query_one("#home_recent_list", ListView)
        assert recent.has_focus
        for width, height in ((80, 24), (79, 24), (40, 16), (132, 42)):
            await pilot.resize_terminal(width, height)
            await pilot.pause()
            assert recent.has_focus
            assert recent.index == 4
            selected = recent.highlighted_child
            assert viewport.region.contains_region(selected.region)
            assert recent.region.contains_region(selected.region)
            assert selected.region.contains_region(selected.query_one(".dashboard_meta").region)


async def test_home_slate_headings_and_cyan_accents(launched_app):
    from textual.geometry import Region

    def rendered_colours(widget):
        return {
            segment.text.strip(): segment.style.color.name
            for line in widget.render_lines(Region(0, 0, *widget.region.size))
            for segment in line
            if segment.text.strip() and segment.style and segment.style.color
        }

    async with launched_app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        home = launched_app.screen
        cyan = rendered_colours(home.query_one("#home_brand"))["›_"]
        assert cyan == "#7dd3fc"
        muted = "#8e929d"
        for selector, title in (
            ("#home_recipes_title", "EXPLORE TOOLS"),
            ("#home_recent_title", "RECENT SESSIONS"),
        ):
            heading = rendered_colours(home.query_one(selector))
            assert " ".join(text for text, colour in heading.items() if colour == muted) == title
            assert any(text.isdigit() and colour == cyan for text, colour in heading.items())
        footer = home.query_one("Footer")
        assert footer.region.height == 1
        assert footer.styles.border_top[0] in ("", "none")
        palette_key = home.query_one("FooterKey.-command-palette")
        assert palette_key.styles.border_left[0] in ("", "none")
        shortcuts = {
            key: colour
            for w in home.query("FooterKey")
            for key, colour in rendered_colours(w).items()
        }
        assert shortcuts["l"] == shortcuts["^p"] == cyan
        assert shortcuts["Learn"] != cyan
        shortcut = home.query_one("FooterKey")
        await pilot.hover(shortcut, offset=(2, 0))
        await pilot.pause()
        hovered = rendered_colours(shortcut)
        assert hovered["l"] == cyan
        assert hovered["Learn"] != shortcuts["Learn"]
        learn = home.query_one("#home_learn_btn", Button)
        assert learn.has_focus
        assert rendered_colours(learn)["▸ LEARN"] == "#0b0b0e"
        assert home.query_one("#home_hero_actions").region.contains_region(learn.region)

        await pilot.resize_terminal(132, 42)
        await pilot.press("left", "down")
        nav = home.query_one("#home_nav_list")
        assert nav.has_focus and nav.highlighted_child.id == "nav_learn_item"
        pointer = rendered_colours(home.query_one("#nav_home_item Static"))
        assert pointer["▸"] == cyan
        assert pointer["Home"] != cyan
        sidebar_brand = rendered_colours(home.query_one("#home_sidebar_brand"))
        assert sidebar_brand["›_"] == cyan
        assert sidebar_brand["CYGUIDE"] == "#ececf0"
        for selector in ("#home_sidebar PaneHeader Label", "#nav_application_heading Static"):
            assert set(rendered_colours(home.query_one(selector)).values()) == {muted}


async def test_home_watermark_responsive_visibility(launched_app):
    from textual.containers import VerticalScroll
    from textual.widgets import Static

    async with launched_app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        home = launched_app.screen
        watermark = home.query_one("#home_brand_watermark", Static)
        viewport = home.query_one("#home_main_scroll", VerticalScroll)
        assert not watermark.can_focus
        assert watermark.has_class("hidden")
        assert viewport.max_scroll_y == 0

        await pilot.resize_terminal(110, 30)
        await pilot.pause()
        assert watermark.has_class("hidden")
        assert viewport.max_scroll_y == 0

        await pilot.resize_terminal(132, 36)
        await pilot.pause()
        assert not watermark.has_class("hidden")
        assert watermark.display
        assert watermark.region.height >= 12
        assert viewport.max_scroll_y == 0
        medium_width = max(len(line) for line in str(watermark.content).splitlines())

        await pilot.resize_terminal(160, 48)
        await pilot.pause()
        assert not watermark.has_class("hidden")
        assert watermark.display
        assert watermark.region.height >= 20
        assert viewport.max_scroll_y == 0
        large_width = max(len(line) for line in str(watermark.content).splitlines())
        assert large_width > medium_width


async def test_home_opens_course_browser_from_shortcut_hero_and_sidebar(launched_app):
    from cyguide.ui.screens.course_browser import CourseBrowserScreen

    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        await pilot.press("c")
        assert isinstance(app.screen, CourseBrowserScreen)
        await pilot.press("escape")
        assert app.screen is home

        assert await pilot.click("#home_courses_btn")
        assert isinstance(app.screen, CourseBrowserScreen)
        await pilot.press("escape")
        assert app.screen is home

        assert await pilot.click("#nav_courses_item")
        assert isinstance(app.screen, CourseBrowserScreen)
        await pilot.press("escape")
        assert app.screen is home
