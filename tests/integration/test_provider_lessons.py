"""Headless proof of provider-local navigation without an engine or tutor."""

from pathlib import Path

import pytest
from textual.app import App
from textual.containers import VerticalScroll
from textual.widgets import Static

from cyguide.pedagogy.courses import CourseBook
from cyguide.ui.screens.courses import CourseScreen


@pytest.mark.proof
@pytest.mark.asyncio
async def test_read_provider_lessons_in_curriculum_order() -> None:
    examples = Path(__file__).resolve().parents[2] / "examples" / "courses"
    book = CourseBook.from_files([examples / "atlas.json", examples / "birch.json"])
    app = App()
    async with app.run_test() as pilot:
        home = app.screen
        await app.push_screen(CourseScreen(book))

        def reading(provider: str, course: str, lesson: str) -> str:
            assert (book.provider.id, book.course.id, book.lesson.id) == (provider, course, lesson)
            text = str(app.screen.query_one("#reading", Static).render())
            assert book.provider.name in text
            assert book.course.title in text
            assert book.lesson.title in text
            return text

        first = reading("atlas", "foundations", "observe")
        assert "09:14 [warning] Backup delayed" in first
        assert "Optional tools" not in first
        await pilot.click("#next-lesson")
        second = reading("atlas", "foundations", "compare")
        assert "09:26 [info] Backup completed" in second
        assert "Optional tools: formatter" in second
        await pilot.press("p")
        birch = reading("birch", "foundations", "compare")
        assert "08:00 UTC" in birch
        assert "formatter" not in birch
        app.screen.query_one(VerticalScroll).focus()
        await pilot.press("right")
        assert "A third log" in reading("birch", "foundations", "observe")
        await pilot.click("#next-provider")
        assert reading("atlas", "foundations", "compare") == second
        await pilot.click("#next-course")
        assert "two-line handover" in reading("atlas", "handover", "observe")
        await pilot.press("c")
        assert reading("atlas", "foundations", "compare") == second
        await pilot.press("left")
        assert reading("atlas", "foundations", "observe") == first
        await pilot.press("escape")
        assert app.screen is home


@pytest.mark.proof
def test_courses_command_reads_without_tool_discovery(monkeypatch):
    from functools import partialmethod

    from ether import ToolRegistry

    from cyguide.cli import main

    def forbid_discovery(*args, **kwargs):
        pytest.fail("Provider lessons must not load a tool registry")

    seen = []

    async def read(pilot):
        await pilot.pause()
        seen.append(str(pilot.app.screen.query_one("#reading", Static).render()))
        await pilot.press("p")
        seen.append(str(pilot.app.screen.query_one("#reading", Static).render()))
        await pilot.press("escape")

    monkeypatch.setattr(ToolRegistry, "load_tools", forbid_discovery)
    monkeypatch.setattr(App, "run", partialmethod(App.run, headless=True, auto_pilot=read))
    examples = Path(__file__).resolve().parents[2] / "examples" / "courses"
    assert main(["courses", str(examples / "atlas.json"), str(examples / "birch.json")]) == 0
    assert "Atlas College" in seen[0]
    assert "Birch Institute" in seen[1]
