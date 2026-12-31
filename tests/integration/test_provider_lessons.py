"""Drive the same Learning Mode screens a learner uses, without external tools."""

import asyncio
from pathlib import Path

import pytest
from textual.containers import VerticalScroll
from textual.widgets import Input, Static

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
    app = CyGuideApp(
        data_dir=str(tmp_path),
        tools_dir=str(tools),
        chooser_enabled=True,
        course_source=FictionalCourses(),
    )
    async with app.run_test(size=(80, 24)) as pilot:
        assert not app.registry.list_tools()
        await pilot.press("c")
        await app.screen.workers.wait_for_complete()
        await pilot.pause()

        await pilot.press("enter")

        def reading():
            return "\n".join(line.text for line in app.screen._compositor.render_strips())

        first = reading()
        assert "Atlas College" in first and "Reading event logs" in first
        assert "09:14 [warning] Backup delayed" in first
        assert "Optional tools" not in first
        await pilot.press("down", "enter")
        second = reading()
        assert "09:26 [info] Backup completed" in second
        assert "Optional tools: formatter" in second
        await pilot.press("up", "enter")
        assert "09:14 [warning] Backup delayed" in reading()
        await pilot.press("escape", "down", "enter", "enter")
        assert "Atlas College" in reading() and "two-line handover" in reading()
        await pilot.press("escape", "down", "enter")
        assert "Birch Institute" in reading() and "08:00 UTC" in reading()
        assert "formatter" not in reading() and "Atlas College" not in reading()
        await pilot.press("down", "enter")
        birch = reading()
        assert "A third log" in birch
        await pilot.press("escape", "escape")
        assert app.screen is app.get_screen("home")
        await pilot.press("c", "down", "down", "enter")
        assert "A third log" in reading()
        await pilot.press("escape", "escape")
        assert app.screen is app.get_screen("home")


async def test_app_without_source_has_no_fixture_entry_point(tmp_path):
    app = CyGuideApp(data_dir=str(tmp_path), chooser_enabled=True)
    async with app.run_test() as pilot:
        assert not app.screen.query("#home_courses_btn")
        assert not app.screen.query("#nav_courses_item")
        await pilot.press("c")
        assert app.screen is app.get_screen("home")
        await pilot.press("l")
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
        chooser_enabled=True,
        course_source=FictionalCourses(),
    )
    async with app.run_test() as pilot:
        assert app.learning_session.select_tool("formatter").recipes == []
        await pilot.press("c", "enter", "down", "enter")
        assert "09:26 [info]" in "\n".join(
            line.text for line in app.screen._compositor.render_strips()
        )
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

    app = CyGuideApp(data_dir=str(tmp_path), chooser_enabled=True, course_source=SlowSource())
    async with app.run_test() as pilot:
        await pilot.press("c")
        await asyncio.wait_for(started.wait(), timeout=3)
        await pilot.press("l")
        await asyncio.wait_for(cancelled.wait(), timeout=3)
        assert isinstance(app.screen, ToolBrowserScreen)


async def test_course_failure_stays_in_browser_and_can_retry(tmp_path):
    class RetrySource(FictionalCourses):
        attempts = 0

        async def load(self):
            self.attempts += 1
            if self.attempts == 1:
                raise ValueError("private lesson")
            return await super().load()

    app = CyGuideApp(data_dir=str(tmp_path), chooser_enabled=True, course_source=RetrySource())
    async with app.run_test() as pilot:
        await pilot.press("c")
        assert app.screen is app.get_screen("home")
        await pilot.press("c", "enter")
        assert "Atlas College" in "\n".join(
            line.text for line in app.screen._compositor.render_strips()
        )


async def test_normal_launch_reads_bundled_exercises_offline(launched_app, formatter):
    """Learn can open real readings without installing tools or configuring AI."""
    _, launch = formatter
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l")
        browser = app.screen
        assert isinstance(browser, ToolBrowserScreen)
        assert not browser.query("#open-courses")
        await pilot.press("ctrl+o")
        assert app.screen is browser
        await pilot.press("escape", "c")
        await pilot.pause()

        await pilot.press("enter")

        def reading():
            return "\n".join(line.text for line in app.screen._compositor.render_strips())

        assert "h45 Labs" in reading()
        assert "Reading Backup Events" in reading()
        await pilot.press("down", "enter")
        assert "Verifying a Recovery Timeline" in reading()
        await pilot.press("tab", "tab", "end")
        await pilot.pause()
        viewport = app.screen.query_one("#recipes_scroll", VerticalScroll)
        assert viewport.scroll_y == viewport.max_scroll_y > 0
        await pilot.press("escape", "escape")
        assert app.screen is app.get_screen("home")
        await pilot.press("c")
        await pilot.pause()
        await pilot.press("enter")
        assert "Verifying a Recovery Timeline" in reading()
        launch.assert_not_awaited()


async def test_course_dashboard_search_progress_and_return(tmp_path):
    app = CyGuideApp(data_dir=str(tmp_path), chooser_enabled=True, course_source=FictionalCourses())
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("c")
        screen = app.screen

        def rendered():
            return "\n".join(line.text for line in screen._compositor.render_strips())

        assert "3 courses" in rendered()
        assert "Reading event logs" in rendered()
        await pilot.press("z", "z", "enter")
        assert "No courses found" in rendered()
        assert not screen.query_one("#open_lesson").display
        await pilot.press("ctrl+u", "down", "slash")
        assert screen.query_one("#search_input", Input).value == "/"
        await pilot.press("ctrl+u", "a", "t", "l", "down")
        assert "2 courses" in rendered()
        await pilot.press("tab", "down")
        assert screen.focused.id == "syllabus"
        assert "Open lesson 2" in rendered()
        await pilot.press("enter")
        assert "Compare two records" in "\n".join(
            line.text for line in app.screen._compositor.render_strips()
        )
        await pilot.press("m", "escape")
        assert app.screen is screen
        assert "IN PROGRESS" in rendered()
        assert "1 of 2 complete" in rendered()
        assert "Resume lesson 2" in rendered()
        assert "2 courses" in rendered()
        await pilot.press("enter", "up", "enter", "m", "escape")
        assert "COMPLETED" in rendered()
        assert "2 of 2 complete" in rendered()
        await pilot.press("escape")
        assert app.screen is app.get_screen("home")


async def test_long_syllabus_keeps_action_visible_through_resize(tmp_path):
    class LongSource:
        async def load(self):
            return (
                Provider.model_validate(
                    {
                        "id": "example",
                        "name": "Example",
                        "courses": [
                            {
                                "id": "course",
                                "title": "Example course",
                                "description": "A course description that wraps over multiple lines at narrow sizes.",
                                "lessons": [
                                    {"id": str(i), "title": f"Lesson {i}", "body": "Example"}
                                    for i in range(30)
                                ],
                            }
                        ],
                    }
                ),
            )

    app = CyGuideApp(data_dir=str(tmp_path), chooser_enabled=True, course_source=LongSource())
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.press("c", "tab", "down")
        screen = app.screen
        for width, height in [(132, 42), (40, 16), (80, 24)]:
            await pilot.resize_terminal(width, height)
            await pilot.pause()
            if width < 80:
                assert not screen.query_one("#browser_container").display
                continue
            syllabus = screen.query_one("#syllabus")
            assert syllabus.has_focus and syllabus.index == 1
            assert screen.query_one("#course_preview").region.contains_region(
                screen.query_one("#open_lesson").region
            )
            assert "Open lesson 2" in "\n".join(
                line.text for line in screen._compositor.render_strips()
            )


async def test_course_marks_and_reading_position_survive_restart(tmp_path):
    def launch():
        return CyGuideApp(
            data_dir=str(tmp_path), chooser_enabled=True, course_source=FictionalCourses()
        )

    def check_catalogue(screen, count):
        strips = screen._compositor.render_strips()
        sidebar = screen.query_one("#tool_list").region
        lines = [
            line.crop(sidebar.x, sidebar.right).text for line in strips[sidebar.y : sidebar.bottom]
        ]
        row = next(line for line in lines if "▎" in line and "Reading event logs" in line)
        assert ("✓" in row) == (count == 2)
        assert ("COMPLETED" if count == 2 else "IN PROGRESS") in "\n".join(lines)
        assert sum("✓" in line for line in lines) == int(count == 2)
        assert f"{count} of 2 complete" in str(screen.query_one("#syllabus_heading").render())
        assert "Resume lesson 2" in str(screen.query_one("#open_lesson").label)

    app = launch()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("c", "enter", "m", "down", "enter", "m", "escape")
        check_catalogue(app.screen, 2)

    reopened = launch()
    async with reopened.run_test(size=(132, 42)) as pilot:
        await pilot.press("c")
        check_catalogue(reopened.screen, 2)
        await pilot.press("enter")
        assert "Compare two records" in "\n".join(
            line.text for line in reopened.screen._compositor.render_strips()
        )
        await pilot.press("m", "escape")
        check_catalogue(reopened.screen, 1)

    final = launch()
    async with final.run_test(size=(80, 24)) as pilot:
        await pilot.press("c")
        check_catalogue(final.screen, 1)


async def test_failed_lesson_mark_leaves_reader_usable(tmp_path, monkeypatch):
    def fail_save():
        raise OSError("private path")

    app = CyGuideApp(data_dir=str(tmp_path), chooser_enabled=True, course_source=FictionalCourses())
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("c", "enter")
        reader = app.screen
        monkeypatch.setattr(reader._course_book, "toggle_complete", fail_save)
        notices = []
        monkeypatch.setattr(reader, "notify", lambda message, **kwargs: notices.append(message))
        await pilot.press("m")
        assert notices and "private path" not in notices[0]
        assert "0 of 2 complete" in str(reader.query_one("#tool_summary_header", Static).render())
        await pilot.press("down", "enter", "escape")
        assert "0 of 2 complete" in str(app.screen.query_one("#syllabus_heading").render())


async def test_damaged_progress_does_not_block_reading_or_get_overwritten(tmp_path):
    path = tmp_path / "course-progress.json"
    path.write_text("damaged", encoding="utf-8")
    app = CyGuideApp(data_dir=str(tmp_path), chooser_enabled=True, course_source=FictionalCourses())
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("c", "enter", "down", "enter", "m")
        assert "Compare two records" in "\n".join(
            line.text for line in app.screen._compositor.render_strips()
        )
        assert "0 of 2 complete" in str(
            app.screen.query_one("#tool_summary_header", Static).render()
        )
        await pilot.press("up", "enter", "escape")
        assert "0 of 2 complete" in str(app.screen.query_one("#syllabus_heading").render())
    assert path.read_text(encoding="utf-8") == "damaged"
