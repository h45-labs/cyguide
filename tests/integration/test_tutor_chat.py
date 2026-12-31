"""Public keyboard paths for Tutor, without model or tool calls."""

import asyncio
from types import SimpleNamespace

import pytest
from textual.widgets import TextArea

pytestmark = [pytest.mark.proof, pytest.mark.asyncio]


async def test_expand_preserves_draft_and_lesson(launched_app):
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l", "enter", "down", "enter", "ctrl+i")
        screen = app.screen
        assert screen.query_one("#tutor_prompt").styles.border_left[0] == "wide"
        composer = screen.query_one("#chat_input", TextArea)
        width = screen.query_one("#learning_copilot_pane").size.width
        await pilot.press("a", "ctrl+j", "b", "f6")
        assert composer.text == "a\nb"
        assert composer.has_focus
        assert not screen.query_one("#lesson_execution_pane").display
        assert screen.query_one("#learning_copilot_pane").size.width == 80
        await pilot.press("escape")
        assert app.screen is screen
        assert screen.query_one("#lesson_execution_pane").display
        assert screen.query_one("#learning_copilot_pane").size.width == width
        assert composer.text == "a\nb"
        assert screen.query_one("#study_card_1").has_class("selected")


async def test_slash_menu_and_conversation_actions(launched_app):
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.press("l", "enter", "ctrl+i", "slash")
        screen = app.screen
        dock = screen.query_one("#chat_dock")
        composer = screen.query_one("#chat_input", TextArea)
        assert dock.suggestions_visible
        await pilot.press("escape")
        assert not dock.suggestions_visible
        assert app.screen is screen
        assert composer.text == "/"
        await pilot.press("h", "e", "tab")
        assert composer.text.strip() == "/help"
        assert not screen.explanation_buffer
        await pilot.press("enter")
        await pilot.pause()
        assert "CyGuide Learning Mode Commands" in screen.explanation_buffer
        assert composer.text == ""
        assert not screen.query("#tutor_heading")
        assert not screen.query("#explanation_toolbar")
        await pilot.press("slash", "c", "o", "p", "y", "enter")
        await pilot.pause()
        assert "CyGuide Learning Mode Commands" in app.clipboard
        await pilot.press("slash", "c", "l", "e", "a", "r", "enter")
        await pilot.pause()
        assert not screen.explanation_buffer
        assert composer.has_focus


async def test_tutor_stream_and_compact_recovery(launched_app, monkeypatch):
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l", "enter")
        screen = app.screen
        await pilot.resize_terminal(40, 16)
        await pilot.press("f6")
        assert app.focused.id == "chat_input"
        release = asyncio.Event()
        started = asyncio.Event()

        async def answer(question):
            assert question == "why"
            yield SimpleNamespace(accumulated="First", is_error=False)
            started.set()
            await release.wait()
            yield SimpleNamespace(accumulated="First reply", is_error=False)

        monkeypatch.setattr(screen.session, "stream_tutor_response", answer)
        await pilot.press("w", "h", "y", "enter")
        try:
            await asyncio.wait_for(started.wait(), 3)
            assert "Writing" in str(screen.query_one("#explanation_status_label").render())
        finally:
            release.set()
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert "First reply" in screen.explanation_buffer
        shot = app.export_screenshot()
        assert "why" in shot
        assert "You" not in shot
        assert "Writing" not in str(screen.query_one("#explanation_status_label").render())
        await pilot.press("escape")
        assert screen.query_one("#lesson_execution_pane").display
        assert not screen.query_one("#learning_copilot_pane").display
        assert app.focused.id != "chat_input"
