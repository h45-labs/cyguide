"""Reusable AI tutor composer widget with auto-growing input and slash command popup."""

from __future__ import annotations

from typing import TYPE_CHECKING

from textual import events
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import OptionList, TextArea
from textual.widgets.option_list import Option

if TYPE_CHECKING:
    pass

# Concise canonical commands supported by LearningSession.evaluate_slash_command.
TUTOR_SLASH_COMMANDS: tuple[tuple[str, str], ...] = (
    ("/summary", "Summarize scan findings and attack surface"),
    ("/flags", "Explain active command flags"),
    ("/recipes", "List workflow recipes for active tool"),
    ("/save", "Save lab checkpoint"),
    ("/load", "Restore a saved checkpoint"),
    ("/clear", "Clear explanation pane"),
    ("/copy", "Copy explanation to clipboard"),
    ("/model", "Show active AI model and status"),
    ("/ai", "Toggle AI explanations (on/off)"),
    ("/help", "Show available tutor commands"),
    ("/bye", "Return to dashboard"),
)

# Exact commands (including LearningSession aliases) that submit on Enter.
EXACT_SLASH_COMMANDS: frozenset[str] = frozenset(
    {cmd for cmd, _ in TUTOR_SLASH_COMMANDS}
    | {
        "/?",
        "/show",
        "/findings",
        "/recipe",
        "/recipies",
        "/checkpoint",
        "/restore",
        "/exit",
        "/quit",
    }
)


class TutorInput(TextArea):
    """Auto-growing 1-4 line tutor input with Input.value compatibility."""

    DEFAULT_CSS = """
    TutorInput {
        border: none;
        padding: 0;
        margin: 0;
        height: 1;
        min-height: 1;
        max-height: 4;
        scrollbar-size: 1 1;
    }
    TutorInput:focus {
        border: none;
    }
    """

    def __init__(
        self,
        text: str = "",
        *,
        placeholder: str = "Ask AI tutor or type / for commands...",
        id: str | None = "chat_input",
        classes: str | None = None,
        disabled: bool = False,
    ) -> None:
        super().__init__(
            text,
            soft_wrap=True,
            tab_behavior="focus",
            show_line_numbers=False,
            highlight_cursor_line=False,
            placeholder=placeholder,
            id=id,
            classes=classes,
            disabled=disabled,
        )

    @property
    def value(self) -> str:
        """Compatibility property matching textual.widgets.Input.value."""
        return self.text

    @value.setter
    def value(self, text: str) -> None:
        self.text = text

    def on_mount(self) -> None:
        self._sync_height()

    def on_text_area_changed(self) -> None:
        self._sync_height()

    def on_resize(self) -> None:
        self._sync_height()

    def _sync_height(self) -> None:
        lines = max(1, min(4, self.wrapped_document.height))
        self.styles.height = lines

    def _composer(self) -> TutorComposer | None:
        parent = self.parent
        return parent if isinstance(parent, TutorComposer) else None

    async def _on_key(self, event: events.Key) -> None:
        if self.read_only:
            await super()._on_key(event)
            return

        composer = self._composer()
        key = event.key

        if key == "ctrl+j":
            event.stop()
            event.prevent_default()
            self.insert("\n")
            return

        if key == "enter":
            event.stop()
            event.prevent_default()
            if composer is not None:
                composer._handle_enter()
            return

        if composer is not None and composer.suggestions_visible:
            if key == "up":
                event.stop()
                event.prevent_default()
                composer._move_selection(-1)
                return
            if key == "down":
                event.stop()
                event.prevent_default()
                composer._move_selection(1)
                return
            if key == "tab":
                event.stop()
                event.prevent_default()
                composer._complete_highlighted()
                return
            if key == "escape":
                if composer.dismiss_suggestions():
                    event.stop()
                    event.prevent_default()
                    return

        await super()._on_key(event)


class TutorComposer(Vertical):
    """Reusable tutor chat dock containing TutorInput and a slash-command popup."""

    DEFAULT_CSS = """
    TutorComposer {
        height: auto;
    }
    TutorComposer #tutor_slash_popup {
        height: auto;
        max-height: 8;
        display: none;
    }
    TutorComposer #tutor_slash_popup.-visible {
        display: block;
    }
    """

    class Submitted(Message):
        """Posted from TutorComposer when the user submits a prompt or exact command."""

        def __init__(self, composer: TutorComposer | None = None, value: str = "") -> None:
            self.composer = composer
            self.value = value
            super().__init__()

        @property
        def control(self) -> TutorComposer | None:
            return self.composer

    def __init__(
        self,
        *,
        placeholder: str = "Ask AI tutor or type / for commands...",
        id: str | None = None,
        classes: str | None = None,
        disabled: bool = False,
    ) -> None:
        super().__init__(id=id, classes=classes, disabled=disabled)
        self._initial_placeholder = placeholder
        self._suggestions_visible = False
        self._suppressed_text: str | None = None

    @property
    def suggestions_visible(self) -> bool:
        """Whether the slash-command popup is currently visible."""
        return self._suggestions_visible

    @property
    def tutor_input(self) -> TutorInput:
        """Return the embedded TutorInput widget."""
        return self.query_one("#chat_input", TutorInput)

    def compose(self):
        popup = OptionList(id="tutor_slash_popup")
        popup.can_focus = False
        yield popup
        yield TutorInput(id="chat_input", placeholder=self._initial_placeholder)

    def dismiss_suggestions(self) -> bool:
        """Hide the slash-command popup if visible. Returns True if it was visible."""
        if not self._suggestions_visible:
            return False
        self._suppressed_text = self.tutor_input.value
        self._hide_suggestions()
        return True

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if event.text_area.id != "chat_input":
            return
        self._sync_suggestions(event.text_area.text)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id != "tutor_slash_popup":
            return
        event.stop()
        if event.option.id is not None:
            self._apply_completion(str(event.option.id))
            self.tutor_input.focus()

    def _hide_suggestions(self) -> None:
        self._suggestions_visible = False
        popup = self.query_one("#tutor_slash_popup", OptionList)
        popup.remove_class("-visible")
        popup.clear_options()

    def _sync_suggestions(self, text: str) -> None:
        if text == self._suppressed_text:
            return
        self._suppressed_text = None

        if "\n" in text or not text.startswith("/") or " " in text:
            self._hide_suggestions()
            return

        prefix = text.lower()
        matches = [(cmd, desc) for cmd, desc in TUTOR_SLASH_COMMANDS if cmd.startswith(prefix)]
        if not matches:
            self._hide_suggestions()
            return

        popup = self.query_one("#tutor_slash_popup", OptionList)
        popup.clear_options()
        popup.add_options([Option(f"{cmd:<9} {desc}", id=cmd) for cmd, desc in matches])
        popup.highlighted = 0
        popup.add_class("-visible")
        self._suggestions_visible = True

    def _move_selection(self, delta: int) -> None:
        popup = self.query_one("#tutor_slash_popup", OptionList)
        if delta < 0:
            popup.action_cursor_up()
        else:
            popup.action_cursor_down()

    def _complete_highlighted(self) -> None:
        popup = self.query_one("#tutor_slash_popup", OptionList)
        idx = popup.highlighted
        if idx is None or idx < 0 or idx >= popup.option_count:
            return
        option = popup.get_option_at_index(idx)
        if option.id is not None:
            self._apply_completion(str(option.id))

    def _apply_completion(self, command: str) -> None:
        chat_input = self.tutor_input
        self._suppressed_text = command
        self._hide_suggestions()
        chat_input.value = command
        chat_input.move_cursor((0, len(command)))

    def _handle_enter(self) -> None:
        raw = self.tutor_input.value
        stripped = raw.strip()
        if self._suggestions_visible:
            if stripped.lower() in EXACT_SLASH_COMMANDS:
                self.dismiss_suggestions()
                self.post_message(self.Submitted(self, raw))
            else:
                self._complete_highlighted()
            return
        self.post_message(self.Submitted(self, raw))
