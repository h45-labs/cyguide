"""Unit tests for TutorComposer and TutorInput widgets."""

import pytest
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Button, OptionList

from cyguide.pedagogy.learning import LearningSession
from cyguide.ui.widgets.tutor_composer import TUTOR_SLASH_COMMANDS, TutorComposer, TutorInput


class ComposerTestApp(App):
    BINDINGS = [
        Binding("escape", "dismiss_or_back", "Back", priority=True),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.submitted_values: list[str] = []
        self.back_calls: int = 0

    def compose(self) -> ComposeResult:
        yield TutorComposer(id="chat_dock")
        yield Button("Send", id="next_focus")

    def on_tutor_composer_submitted(self, event: TutorComposer.Submitted) -> None:
        chat_input = self.query_one("#chat_input", TutorInput)
        self.submitted_values.append(chat_input.value)
        assert event.value == chat_input.value

    def action_dismiss_or_back(self) -> None:
        if self.query_one(TutorComposer).dismiss_suggestions():
            return
        self.back_calls += 1


@pytest.mark.asyncio
async def test_tutor_composer_lifecycle_submission_and_slash_popup():
    app = ComposerTestApp()
    async with app.run_test(size=(60, 24)) as pilot:
        dock = app.query_one("#chat_dock", TutorComposer)
        chat_input = app.query_one("#chat_input", TutorInput)
        next_btn = app.query_one("#next_focus", Button)
        popup = dock.query_one("#tutor_slash_popup", OptionList)

        async def reset_state() -> None:
            dock.dismiss_suggestions()
            chat_input.value = ""
            app.submitted_values.clear()
            app.back_calls = 0
            chat_input.focus()
            await pilot.pause()

        # 1. Mount, value, placeholder, and autogrow
        assert dock.tutor_input is chat_input
        assert chat_input.size.height == 1

        chat_input.placeholder = "Ask Tutor or /help"
        assert chat_input.placeholder == "Ask Tutor or /help"

        chat_input.value = "line1\nline2"
        await pilot.pause()
        assert chat_input.value == "line1\nline2"
        assert chat_input.size.height == 2

        chat_input.value = "1\n2\n3\n4\n5\n6"
        await pilot.pause()
        assert chat_input.size.height == 4

        chat_input.value = ""
        await pilot.pause()
        assert chat_input.size.height == 1

        # 2. Enter submits and Ctrl+J inserts newline
        await reset_state()
        await pilot.press("h", "i", "ctrl+j", "t", "h", "e", "r", "e")
        await pilot.pause()
        assert chat_input.value == "hi\nthere"
        assert app.submitted_values == []
        assert chat_input.size.height == 2

        await pilot.press("enter")
        await pilot.pause()
        assert app.submitted_values == ["hi\nthere"]

        # 3. Tab focus traversal when popup hidden
        await reset_state()
        assert app.focused is chat_input
        assert dock.suggestions_visible is False

        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is next_btn

        # 4. Slash popup navigation, Tab complete, and no partial submit
        await reset_state()
        await pilot.press("slash")
        await pilot.pause()
        assert dock.suggestions_visible is True
        assert popup.option_count == len(TUTOR_SLASH_COMMANDS)
        assert popup.highlighted == 0

        await pilot.press("down")
        await pilot.pause()
        assert popup.highlighted == 1
        await pilot.press("up")
        await pilot.pause()
        assert popup.highlighted == 0

        # Filter to /summary and /save with "/s"
        await pilot.press("s")
        await pilot.pause()
        assert dock.suggestions_visible is True
        assert popup.option_count == 2  # /summary, /save

        # Enter on partial "/s" must complete, NOT submit!
        await pilot.press("enter")
        await pilot.pause()
        assert chat_input.value == "/summary"
        assert dock.suggestions_visible is False
        assert app.submitted_values == []

        # Enter now on exact "/summary" submits!
        await pilot.press("enter")
        await pilot.pause()
        assert app.submitted_values == ["/summary"]

        # Test Tab completion keeps focus and does not traverse
        chat_input.value = "/he"
        await pilot.pause()
        assert dock.suggestions_visible is True
        await pilot.press("tab")
        await pilot.pause()
        assert chat_input.value == "/help"
        assert dock.suggestions_visible is False
        assert app.focused is chat_input
        assert app.submitted_values == ["/summary"]

        # 5. Enter on exact command while popup visible submits
        await reset_state()
        chat_input.value = "/help"
        await pilot.pause()
        assert dock.suggestions_visible is True

        await pilot.press("enter")
        await pilot.pause()
        assert dock.suggestions_visible is False
        assert app.submitted_values == ["/help"]

        # 6. Dismiss suggestions and priority Escape
        await reset_state()
        assert dock.dismiss_suggestions() is False

        chat_input.value = "/fl"
        await pilot.pause()
        assert dock.suggestions_visible is True

        # Priority Esc dismisses popup without triggering screen back action
        await pilot.press("escape")
        await pilot.pause()
        assert dock.suggestions_visible is False
        assert app.back_calls == 0

        # Second Esc falls through to screen back action
        await pilot.press("escape")
        await pilot.pause()
        assert app.back_calls == 1

        # 7. Mouse select completes command
        await reset_state()
        chat_input.value = "/c"
        await pilot.pause()
        assert dock.suggestions_visible is True

        # Click second option (/copy) in popup (row 0 is top border, row 1 is /clear, row 2 is /copy)
        await pilot.click("#tutor_slash_popup", offset=(2, 2))
        await pilot.pause()
        assert chat_input.value == "/copy"
        assert dock.suggestions_visible is False
        assert app.focused is chat_input
        assert app.submitted_values == []


def test_slash_commands_match_learning_session():
    session = LearningSession(store=None, registry=None, execution=None)  # type: ignore[arg-type]
    for cmd, _ in TUTOR_SLASH_COMMANDS:
        result = session.evaluate_slash_command(cmd)
        assert result is not None
        assert "Unknown command" not in (result.message or "")
