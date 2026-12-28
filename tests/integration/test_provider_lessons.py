"""Drive the same Learning Mode screens a learner uses, without external tools."""

import asyncio
from pathlib import Path

import pytest
from textual.widgets import Static

from cyguide.app import CyGuideApp
from cyguide.pedagogy.courses import Provider
from cyguide.ui.screens.tool_browser import ToolBrowserScreen

pytestmark = [pytest.mark.proof, pytest.mark.asyncio]


class FictionalCourses:
    """Two local fixtures for course order and provider isolation checks."""

    async def load(self) -> tuple[Provider, ...]:
        directory = Path(__file__).resolve().parents[1] / "fixtures" / "courses"
        return tuple(
            Provider.model_validate_json((directory / name).read_bytes())
            for name in ("atlas.json", "birch.json")
        )


async def test_read_provider_lessons_in_learning_mode(tmp_path):
    tools = tmp_path / "empty"
    tools.mkdir()
    app = CyGuideApp(data_dir=str(tmp_path), tools_dir=str(tools), course_source=FictionalCourses())
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("ctrl+l")
        browser = app.screen
        assert isinstance(browser, ToolBrowserScreen)
        assert not app.registry.list_tools()
        assert await pilot.click("#open-courses")
        await browser.workers.wait_for_complete()
        await pilot.pause()

        def reading():
            return str(app.screen.query_one("#reading", Static).render())

        first = reading()
        assert "Atlas College" in first and "Reading event logs" in first
        assert "09:14 [warning] Backup delayed" in first
        assert "Optional tools" not in first
        await pilot.click("#next-lesson")
        second = reading()
        assert "09:26 [info] Backup completed" in second
        assert "Optional tools: formatter" in second
        await pilot.press("p")
        assert "Birch Institute" in reading() and "08:00 UTC" in reading()
        assert "formatter" not in reading() and "Atlas College" not in reading()
        await pilot.press("right")
        birch = reading()
        assert "A third log" in birch
        await pilot.click("#next-provider")
        assert reading() == second
        await pilot.press("c")
        assert "two-line handover" in reading()
        await pilot.press("p")
        assert reading() == birch
        await pilot.press("p")
        assert "Writing a handover" in reading()
        await pilot.press("c")
        assert reading() == second
        await pilot.press("left")
        assert reading() == first
        await pilot.press("escape")
        assert app.screen is browser
        await pilot.press("ctrl+o")
        assert reading() == first
        await pilot.press("escape", "escape")
        assert app.screen is app.get_screen("dashboard")


async def test_personal_learning_has_no_fixture_entry_point(tmp_path):
    app = CyGuideApp(data_dir=str(tmp_path))
    async with app.run_test() as pilot:
        await pilot.press("ctrl+l")
        assert isinstance(app.screen, ToolBrowserScreen)
        assert not app.screen.query("#open-courses")
        await pilot.press("ctrl+o")
        assert isinstance(app.screen, ToolBrowserScreen)


async def test_manifest_without_recipes_keeps_courses_accessible(tmp_path, formatter, monkeypatch):
    _, launch = formatter
    monkeypatch.setenv("ETHER_PLUGIN_TRUST_MODE", "dev")
    app = CyGuideApp(
        data_dir=str(tmp_path),
        tools_dir=str(tmp_path / "tools"),
        course_source=FictionalCourses(),
    )
    async with app.run_test() as pilot:
        assert app.learning_session.select_tool("formatter").recipes == []
        await pilot.press("ctrl+l", "ctrl+o", "right")
        assert "09:26 [info]" in str(app.screen.query_one("#reading", Static).render())
        launch.assert_not_awaited()


async def test_leaving_browser_cancels_pending_course_load(tmp_path):
    started = asyncio.Event()
    cancelled = asyncio.Event()

    class SlowSource:
        async def load(self):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

    app = CyGuideApp(data_dir=str(tmp_path), course_source=SlowSource())
    async with app.run_test() as pilot:
        await pilot.press("ctrl+l")
        await pilot.press("ctrl+o")
        await asyncio.wait_for(started.wait(), timeout=3)
        await pilot.press("escape")
        await asyncio.wait_for(cancelled.wait(), timeout=3)
        assert app.screen is app.get_screen("dashboard")


async def test_course_failure_stays_in_browser_and_can_retry(tmp_path):
    class RetrySource(FictionalCourses):
        attempts = 0

        async def load(self):
            self.attempts += 1
            if self.attempts == 1:
                raise ValueError("private lesson")
            return await super().load()

    app = CyGuideApp(data_dir=str(tmp_path), course_source=RetrySource())
    async with app.run_test() as pilot:
        await pilot.press("ctrl+l", "ctrl+o")
        assert isinstance(app.screen, ToolBrowserScreen)
        await pilot.press("ctrl+o")
        assert "Atlas College" in str(app.screen.query_one("#reading", Static).render())
