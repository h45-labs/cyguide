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
async def test_composer_mount_value_placeholder_and_autogrow():
    app = ComposerTestApp()
    async with app.run_test(size=(60, 24)) as pilot:
        dock = app.query_one("#chat_dock", TutorComposer)
        chat_input = app.query_one("#chat_input", TutorInput)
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


@pytest.mark.asyncio
async def test_enter_submits_and_ctrl_j_inserts_newline():
    app = ComposerTestApp()
    async with app.run_test(size=(60, 24)) as pilot:
        chat_input = app.query_one("#chat_input", TutorInput)
        chat_input.focus()
        await pilot.pause()

        await pilot.press("h", "i", "ctrl+j", "t", "h", "e", "r", "e")
        await pilot.pause()
        assert chat_input.value == "hi\nthere"
        assert app.submitted_values == []
        assert chat_input.size.height == 2

        await pilot.press("enter")
        await pilot.pause()
        assert app.submitted_values == ["hi\nthere"]


@pytest.mark.asyncio
async def test_tab_focus_traversal_when_popup_hidden():
    app = ComposerTestApp()
    async with app.run_test(size=(60, 24)) as pilot:
        dock = app.query_one("#chat_dock", TutorComposer)
        chat_input = app.query_one("#chat_input", TutorInput)
        next_btn = app.query_one("#next_focus", Button)

        chat_input.focus()
        await pilot.pause()
        assert app.focused is chat_input
        assert dock.suggestions_visible is False

        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is next_btn


@pytest.mark.asyncio
async def test_slash_popup_navigation_tab_complete_and_no_partial_submit():
    app = ComposerTestApp()
    async with app.run_test(size=(60, 24)) as pilot:
        dock = app.query_one("#chat_dock", TutorComposer)
        chat_input = app.query_one("#chat_input", TutorInput)
        popup = dock.query_one("#tutor_slash_popup", OptionList)
        chat_input.focus()
        await pilot.pause()

        # Type "/" to open all commands
        await pilot.press("slash")
        await pilot.pause()
        assert dock.suggestions_visible is True
        assert popup.option_count == len(TUTOR_SLASH_COMMANDS)
        assert popup.highlighted == 0

        # Navigate Down / Up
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


@pytest.mark.asyncio
async def test_slash_popup_enter_on_exact_command_while_visible_submits():
    app = ComposerTestApp()
    async with app.run_test(size=(60, 24)) as pilot:
        dock = app.query_one("#chat_dock", TutorComposer)
        chat_input = app.query_one("#chat_input", TutorInput)
        chat_input.focus()
        await pilot.pause()

        chat_input.value = "/help"
        await pilot.pause()
        assert dock.suggestions_visible is True

        await pilot.press("enter")
        await pilot.pause()
        assert dock.suggestions_visible is False
        assert app.submitted_values == ["/help"]


@pytest.mark.asyncio
async def test_dismiss_suggestions_and_priority_escape():
    app = ComposerTestApp()
    async with app.run_test(size=(60, 24)) as pilot:
        dock = app.query_one("#chat_dock", TutorComposer)
        chat_input = app.query_one("#chat_input", TutorInput)
        chat_input.focus()
        await pilot.pause()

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


@pytest.mark.asyncio
async def test_slash_popup_mouse_select_completes_command():
    app = ComposerTestApp()
    async with app.run_test(size=(60, 24)) as pilot:
        dock = app.query_one("#chat_dock", TutorComposer)
        chat_input = app.query_one("#chat_input", TutorInput)
        chat_input.focus()
        await pilot.pause()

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
