"""TDD integration tests for HomeScreen navigation, focus, and scroll stability."""

from uuid import UUID, uuid4

import pytest
from ether.schemas.power import JobStatus, JobStatusEnum
from textual.widgets import Button, ListView

pytestmark = [pytest.mark.proof, pytest.mark.asyncio]


async def test_tab_order_visits_only_usable_controls(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        # Empty state: no resume, no recent list, no view_all, no running badge.
        expected_empty = [
            "home_learn_btn",
            "home_practice_btn",
            "home_recipes_list",
            "home_browse_all_btn",
            "home_nav_list",
        ]
        seen = [home.focused.id]
        for _ in range(len(expected_empty) - 1):
            await pilot.press("tab")
            seen.append(home.focused.id)
        assert seen == expected_empty
        await pilot.press("tab")
        assert home.focused.id == expected_empty[0]

        # Shift+Tab walks in reverse order without landing on scroll containers.
        await pilot.press("shift+tab")
        assert home.focused.id == "home_nav_list"

        # Populated state with >5 sessions and a running job.
        ws = await app.workspaces.create_workspace("Labs")
        session_ids = []
        for idx in range(6):
            session_ids.append(await app.workspaces.create_session(ws, f"Session {idx + 1}"))
        job = JobStatus(
            job_id=uuid4(),
            session_id=UUID(session_ids[0]),
            tool_name="test",
            status=JobStatusEnum.RUNNING,
        )
        app.power_facade.register_job(job)
        await pilot.press("p", "escape", "tab")
        await pilot.pause()

        expected_full = [
            "home_running_badge",
            "home_resume_btn",
            "home_learn_btn",
            "home_practice_btn",
            "home_recipes_list",
            "home_browse_all_btn",
            "home_recent_list",
            "home_view_all_btn",
            "home_nav_list",
        ]
        seen_full = [home.focused.id]
        for _ in range(len(expected_full) - 1):
            await pilot.press("tab")
            assert home.focused.id != "home_main_scroll"
            seen_full.append(home.focused.id)
        assert seen_full == expected_full

        # Narrow size hides sidebar and keeps only usable controls in Tab order.
        await pilot.resize_terminal(40, 16)
        home.query_one("#home_running_badge").focus()
        await pilot.pause()
        seen_narrow = [home.focused.id]
        for _ in range(len(expected_full) - 2):
            await pilot.press("tab")
            assert home.focused.id != "home_main_scroll"
            seen_narrow.append(home.focused.id)
        assert seen_narrow == expected_full[:-1]


async def test_narrow_stacked_and_wide_arrow_navigation(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        ws = await app.workspaces.create_workspace("Labs")
        for idx in range(6):
            await app.workspaces.create_session(ws, f"Session {idx + 1}")
        await pilot.press("p", "escape")
        await pilot.pause()

        # Wide: hero actions -> recent via practice -> view_all -> browse_all -> recipes -> nav.
        await pilot.press("right", "right")
        assert home.focused.id == "home_practice_btn"
        await pilot.press("down")
        assert home.focused.id == "home_recent_list"
        for _ in range(5):
            await pilot.press("down")
        assert home.focused.id == "home_view_all_btn"
        await pilot.press("left")
        assert home.focused.id == "home_browse_all_btn"
        await pilot.press("right")
        assert home.focused.id == "home_view_all_btn"
        await pilot.press("up")
        assert home.focused.id == "home_recent_list"
        await pilot.press("left")
        assert home.focused.id == "home_recipes_list"
        await pilot.press("right")
        assert home.focused.id == "home_recent_list"
        assert home.focused.index == 4
        for _ in range(5):
            await pilot.press("up")
        assert home.focused.id == "home_practice_btn"

        # Narrow stacked: vertical order is actions -> recipes -> browse_all -> recent -> view_all.
        await pilot.resize_terminal(40, 16)
        home.query_one("#home_practice_btn").focus()
        await pilot.pause()
        await pilot.press("down")
        assert home.focused.id == "home_recipes_list"
        # Left/right stop at outer edges in stacked lists.
        await pilot.press("right")
        assert home.focused.id == "home_recipes_list"
        await pilot.press("left")
        assert home.focused.id == "home_recipes_list"

        recipes_count = len(home.query_one("#home_recipes_list", ListView).children)
        for _ in range(recipes_count):
            await pilot.press("down")
        assert home.focused.id == "home_browse_all_btn"
        await pilot.press("down")
        assert home.focused.id == "home_recent_list"
        await pilot.press("up")
        assert home.focused.id == "home_browse_all_btn"
        await pilot.press("down")
        assert home.focused.id == "home_recent_list"
        for _ in range(5):
            await pilot.press("down")
        assert home.focused.id == "home_view_all_btn"
        # Outer bottom edge stops.
        await pilot.press("down")
        assert home.focused.id == "home_view_all_btn"


async def test_focus_and_scroll_preserved_across_dialogs_and_navigation(launched_app):
    app = launched_app
    async with app.run_test(size=(40, 16)) as pilot:
        home = app.screen
        ws = await app.workspaces.create_workspace("Labs")
        for idx in range(6):
            await app.workspaces.create_session(ws, f"Session {idx + 1}")
        await pilot.press("p", "escape")
        await pilot.pause()

        recipes = home.query_one("#home_recipes_list", ListView)
        recent = home.query_one("#home_recent_list", ListView)
        recipes.index = 1
        recent.index = 3
        home.query_one("#home_view_all_btn").focus()
        await pilot.pause()
        scroll_y = home.query_one("#home_main_scroll").scroll_y
        assert scroll_y > 0

        # Help dialog round-trip preserves focus, indices, and scroll.
        await pilot.press("f1")
        assert app.screen is not home
        await pilot.press("escape")
        assert app.screen is home
        assert home.focused.id == "home_view_all_btn"
        assert recipes.index == 1
        assert recent.index == 3
        assert home.query_one("#home_main_scroll").scroll_y == pytest.approx(scroll_y)

        # Settings dialog round-trip preserves focus, indices, and scroll.
        await pilot.press("s")
        assert app.screen is not home
        await pilot.press("escape")
        assert app.screen is home
        assert home.focused.id == "home_view_all_btn"
        assert recipes.index == 1
        assert recent.index == 3
        assert home.query_one("#home_main_scroll").scroll_y == pytest.approx(scroll_y)

        # Screen navigation (Practice) round-trip preserves focus, indices, and scroll.
        await pilot.press("p")
        assert app.screen is app.get_screen("dashboard")
        await pilot.press("escape")
        assert app.screen is home
        assert home.focused.id == "home_view_all_btn"
        assert recipes.index == 1
        assert recent.index == 3
        assert home.query_one("#home_main_scroll").scroll_y == pytest.approx(scroll_y)


async def test_nearest_valid_fallback_when_item_or_control_removed(launched_app):
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        home = app.screen
        ws = await app.workspaces.create_workspace("Labs")
        sessions = []
        for idx in range(6):
            sessions.append(await app.workspaces.create_session(ws, f"Session {idx + 1}"))
        await pilot.press("p", "escape")
        await pilot.pause()

        recent = home.query_one("#home_recent_list", ListView)
        # Select last visible item (index 4) and focus view_all_btn.
        recent.index = 4
        home.query_one("#home_view_all_btn").focus()
        await pilot.pause()

        # Close one session so total drops from 6 to 5 (view_all_btn disappears).
        await app.workspaces.close_session(sessions[0])
        await pilot.press("s", "escape")
        await pilot.pause()
        assert not home.query_one("#home_view_all_btn", Button).display
        assert home.focused.id == "home_recent_list"
        # Specifically close the last visible item (index 4) and verify index falls back to 3, not 0.
        last_key = (await app.dashboard_service.snapshot()).recent[4].key
        recent.index = 4
        await app.workspaces.close_session(last_key)
        await pilot.press("p", "escape")
        await pilot.pause()
        assert recent.index == 3

        # Close all remaining sessions while recent list is focused -> falls back to valid action.
        for item in (await app.dashboard_service.snapshot()).recent:
            await app.workspaces.close_session(item.key)
        await pilot.press("p", "escape")
        await pilot.pause()
        assert not recent.display
        assert home.focused is not None
        assert home.focused.display and not home.focused.disabled
        assert home.focused.id == "home_learn_btn"


async def test_resize_keeps_focus_visible_and_collapses_sidebar_cleanly(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        ws = await app.workspaces.create_workspace("Labs")
        for idx in range(4):
            await app.workspaces.create_session(ws, f"Session {idx + 1}")
        await pilot.press("p", "escape")
        await pilot.pause()

        # Focus sidebar from resume button, then shrink terminal below sidebar threshold.
        home.query_one("#home_practice_btn").focus()
        await pilot.press("left", "left", "left")
        assert home.focused.id == "home_nav_list"
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert home.focused.id == "home_resume_btn"

        # Focus recent list at wide size, then shrink to 40x16 and ensure focused widget stays visible.
        home.query_one("#home_recent_list").focus()
        await pilot.resize_terminal(40, 16)
        await pilot.pause()
        assert home.focused.id == "home_recent_list"
        scroll = home.query_one("#home_main_scroll")
        assert scroll.region.overlaps(home.focused.region)


async def test_background_refresh_does_not_steal_focus(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        ws = await app.workspaces.create_workspace("Labs")
        sid = await app.workspaces.create_session(ws, "Study")
        await pilot.press("p", "escape")
        home.query_one("#home_practice_btn").focus()
        await pilot.pause()

        job = JobStatus(
            job_id=uuid4(),
            session_id=UUID(sid),
            tool_name="test",
            status=JobStatusEnum.RUNNING,
        )
        app.power_facade.register_job(job)
        await pilot.pause()
        assert home.query_one("#home_running_badge", Button).display
        assert home.focused.id == "home_practice_btn"
