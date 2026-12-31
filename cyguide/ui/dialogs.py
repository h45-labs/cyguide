import time
from typing import Any, Callable, Optional

from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Static

from cyguide.ui.presentation import build_wordmark
from cyguide.ui.widgets.controls import ActionBar, ShortcutHints
from cyguide.ui.widgets.forms import (
    FieldValidationIssue,
    FormErrorLabel,
    clear_field_error,
    focus_first_invalid,
)

SHORTCUTS_MD = """
# CyGuide Keyboard Shortcuts & Hotkeys

## Global & Help
* **`F1`**: Show this Keyboard Shortcuts & Hotkeys Help dialog
* **`Ctrl+P`**: Open Command Palette (Commands, Settings, Diagnostics, Health)
* **`Ctrl+/`**: Dismiss active notification (one at a time)
* **`Q` / `Ctrl+Q`**: Quit Application

## Command Palette (`Ctrl+P`)
* **`Ctrl+P`**: Open the Command Palette modal from any screen
* **`Type text`**: Fuzzy search commands in real time
* **`Up` / `Down`**: Navigate matching commands
* **`Enter` / `Right (→)`**: Execute highlighted command or open Config
* **`Left (←)`**: Return to parent command list or dismiss modal
* **`PageUp` / `PageDown`** or **`F2`–`F5`**: Switch Configuration tabs (`Ollama` ↔ `Cloud AI` ↔ `Database` ↔ `Tools`)
* **`Esc`**: Dismiss Command Palette
* **Quick Commands**: `Toggle Animations`, `Tool Health`, `Config`, `Hotkeys`

## Home
* **`L` / `C` / `P`**: Learn, Courses (when available) or Practice
* **Arrow keys / Tab**: Move between controls. Below 80 columns, move down through stacked lists.
* **Up** from the main buttons selects the running Practice jobs indicator when available.
* **Enter**: Resume or open the selection
* **`Ctrl+B`**: Toggle the sidebar at 110 columns or wider
* **`Alt+[` / `Alt+]`** or **`Ctrl+[` / `Ctrl+]`**: Shrink or expand the sidebar
* **`S`**: Settings

## Practice Dashboard
* **`F1`**: Show Shortcuts / Help dialog
* **`Ctrl+N`**: New Workspace
* **`Ctrl+S`**: New Session
* **`Ctrl+H`**: Toggle Session History (Active vs. Archived)
* **`Ctrl+A` / `c`**: Archive / Reopen Engagement
* **`F2`** edits the highlighted workspace or session in place. **Enter** saves and **Esc** cancels.
* **`Ctrl+D`**: Toggle Delete Mode / Confirm Deletion
* **`Ctrl+M`**: Toggle Organize (Move) Mode / Confirm Move
* **`Space`**: Select/check item (in Delete/Organize modes)
* **`Ctrl+B`** toggles Workspaces. Drag its divider or use **`Ctrl+[` / `Ctrl+]`** to resize it.
* **`Enter`**: Open highlighted Session into Power Mode
* **`Up` / `Down`**: Navigate items in list
* **`Esc`**: Cancel the current action or return to Home
* **`Q`**: Quit Application

## Learn catalogue
* Type to search by tool, category, recipe or flag.
* **`Ctrl+U`** clears the search and shows all tools.
* **`Up` / `Down`** move through tools. **`Down`** returns from search to the list.
* **`Ctrl+Up` / `Ctrl+Down`** jump between categories in the list.
* **`Tab` / `Shift+Tab`** move between controls and scrollable details.
* **`Enter` / `Right`** open the highlighted tool from the list.
* A **✓** beside a tool means all its recipes are complete.
* **`Esc`** returns to Home. **`Ctrl+Q`** quits.

## Courses
* Open Courses from Home with **`C`**. Search by course or provider. **`Enter`** starts or resumes a course.
* **`Tab`** from the list browses the syllabus. Choose a lesson with **`↑/↓`** and **`Enter`**.
* In Learning Mode, choose a lesson with **`↑/↓`** and **`Enter`**, and press **`M`** to toggle completion.
* A **✓** beside a course means all its lessons are complete. CyGuide saves your place and marks locally.
* **`Esc`** returns to Courses, then to Home or Learn.

## Learning Mode
* **`M`** in the Recipes list marks the highlighted recipe complete or undoes the mark. Marks survive restarts.
* **`↑` / `↓` then `Enter`** in the Recipes list jumps to a reading. Bundled readings leave the command unchanged.
* **`Ctrl+Left` / `Ctrl+Right`** cycles Recipes, Output and Theory. From Recipes, press **`Ctrl+Left`** for offline Theory.
* **`Ctrl+I`** opens the Tutor prompt.
* **`F6`**: Expand Tutor and Notes full-screen, or restore the lesson.
* **`Enter`** sends a message. **`Ctrl+J`** inserts a line break.
* **`/`** lists commands. Move with **`↑` / `↓`** and complete with **`Tab`**.
* **`/copy` / `/clear`** copy or clear the conversation (**`Ctrl+C`** copies selected text). **`Esc`** closes suggestions or the expanded view first.
* **`Ctrl+N`** opens Notes, even without a model
* **`Ctrl+Alt+E`**: Export Student Notes to Markdown file
* **`Ctrl+B`**: Toggle configuration
* **`Ctrl+Alt+B`**: Toggle Tutor and Notes
* **`Ctrl+[` / `Ctrl+]` (or `Alt+[` / `Alt+]`)**: Shrink / Expand Left Sidebar width
* **`Ctrl+Alt+[` / `Ctrl+Alt+]`**: Expand / Shrink Right Copilot width
* **`Ctrl+S` / `Ctrl+O`**: Save / Load Lab Checkpoint (.cyglab)
* **`Ctrl+Alt+R`**: Reset Lab Session (clears active scan & notes)
* **`Ctrl+G`**: Toggle Sidebar Graph View / Recipes View
* **`RUN` / `STOP`** starts or stops the configured command
* **`ASK AI`** asks Tutor about the current command or workflow
* **`AI ON / OFF`** controls questions and automatic explanations when a model is available
* **`COPY` / `Ctrl+Y`**: Copy explanations or raw terminal output to clipboard
* **AI Tutor Chat (`/` commands)**:
  - `/summary` — Summarize scan findings and risk profile
  - `/flags` — Explain tool flags and CLI arguments
  - `/recipes` — List workflow recipes with security best practices
  - `/model` — Show the current model and lesson status
  - `/help` — View available tutor commands
* **`Esc`**: Return to the Learn catalogue with your search and selection
* **`Q` / `Ctrl+Q`**: Quit Application

## Power Mode (Advanced Operator Workspace)
* **`F1`**: Show Shortcuts / Help dialog
* **`F3`** opens session context from the prompt. **`Esc`** returns to the draft.
* **`Ctrl+T`**: Open New Terminal Tab
* **`Ctrl+W`**: Close Active Terminal Tab (safely terminates running process)
* **`Ctrl+Y`**: Copy Active Terminal Tab Log to Clipboard
* **`Ctrl+K`**: Kill / Terminate Running Job (`SIGTERM`)
* **`Ctrl+R`**: Reopen Archived Session (Restores Write Mode)
* **`Ctrl+PageUp / PageDown`**: Switch Terminal Tabs
* **`Shift+Enter` / `Alt+Enter` / `Ctrl+J`**: Run Command in New Tab
* **`Ctrl+Tab / Ctrl+Shift+Tab`**: Switch Sessions
* **`Ctrl+Right / Ctrl+Left`**: Switch Sessions (Alt)
* **`Ctrl+B`**: Toggle Sidebar (Hide Browser & Job Queue)
* **`Ctrl+[` / `Ctrl+]` (or `Alt+[` / `Alt+]`)**: Shrink / Expand Left Sidebar Width
* **`Ctrl+Alt+[` / `Ctrl+Alt+]`**: Expand / Shrink Right Scratchpad Width
* **`Ctrl+N`**: Toggle Note Taking Scratchpad
* **`Ctrl+G`**: Toggle Global Entity Graph (Workspace-wide view)
* **`Ctrl+E`**: Export Session Report & Database Archive
* **`Ctrl+L`**: Toggle Raw Shell Lock
* **`!` prefix**: One-time Raw Shell Command
* **`Tab`**: Auto-complete Filenames (in Shell-Locked mode)
* **`Up / Down`**: Command History
* **`?` or `help`**: Show shortcuts menu
* **`Esc`**: Return to Dashboard

## Entity Browser
* **`Enter` / Click**: Select Entity Node (sets context variables)
* **`F2`** edits the session title from the prompt or an alias in the entity tree. **Enter** saves and **Esc** cancels.
* **`Type in Search Box`**: Real-time filtering of hosts, ports, services, domains, and aliases
"""


class ConfirmationDialog(ModalScreen[bool]):
    """A generic centered confirmation dialog."""

    def __init__(
        self,
        message: str,
        confirm_label: str = "Confirm",
        cancel_label: str = "Cancel",
        is_destructive: bool = True,
    ):
        super().__init__()
        self.message = message
        self.confirm_label = confirm_label
        self.cancel_label = cancel_label
        self.is_destructive = is_destructive

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm_dialog_card"):
            yield Label(self.message, id="dialog_message")
            with ActionBar(classes="dialog_buttons dialog-actions"):
                variant = "error" if self.is_destructive else "primary"
                confirm_cls = (
                    "action-danger action-compact"
                    if self.is_destructive
                    else "action-primary action-compact"
                )
                yield Button(self.confirm_label, variant=variant, id="confirm", classes=confirm_cls)
                yield Button(
                    self.cancel_label,
                    variant="default",
                    id="cancel",
                    classes="action-secondary action-compact",
                )

    def on_mount(self) -> None:
        def focus_default():
            try:
                target_id = "#cancel" if self.is_destructive else "#confirm"
                self.query_one(target_id, Button).focus()
            except Exception:
                pass

        self.call_after_refresh(focus_default)

    def on_key(self, event: events.Key) -> None:
        if event.key in ("up", "down"):
            event.stop()
            if self.query_one("#confirm", Button).has_focus:
                self.query_one("#cancel", Button).focus()
            else:
                self.query_one("#confirm", Button).focus()
        elif event.key == "escape":
            event.stop()
            self.dismiss(False)

    def dismiss(self, result: bool = False) -> Any:
        if getattr(self, "_dismissed", False):
            return None
        self._dismissed = True
        return super().dismiss(result)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "confirm":
            self.dismiss(True)
        else:
            self.dismiss(False)


class RenameDialog(ModalScreen[str]):
    """A modal dialog to rename a workspace, session, or entity."""

    def __init__(
        self,
        prompt: str,
        initial_value: str,
        validator: Optional[Callable[[str], Optional[str]]] = None,
    ):
        super().__init__()
        self.prompt = prompt
        self.initial_value = initial_value
        self.validator = validator

    def compose(self) -> ComposeResult:
        with Vertical(id="rename_dialog"):
            yield Label(self.prompt, id="rename_prompt")
            yield Input(value=self.initial_value, id="rename_input")
            yield FormErrorLabel("rename_input")
            with ActionBar(classes="dialog_buttons dialog-actions"):
                yield Button(
                    "Save",
                    variant="primary",
                    id="save",
                    classes="action-primary action-compact",
                )
                yield Button(
                    "Cancel",
                    variant="default",
                    id="cancel",
                    classes="action-secondary action-compact",
                )

    def on_mount(self) -> None:
        def focus_input():
            try:
                inp = self.query_one("#rename_input", Input)
                inp.focus()
                inp.action_select_all()
            except Exception:
                pass

        self.call_after_refresh(focus_input)

    def on_key(self, event: events.Key) -> None:
        if event.key == "escape":
            event.stop()
            self.dismiss(None)
            return

        try:
            inp = self.query_one("#rename_input", Input)
            btn_save = self.query_one("#save", Button)
            btn_cancel = self.query_one("#cancel", Button)
        except Exception:
            return

        if inp.has_focus:
            if event.key == "down":
                event.stop()
                btn_save.focus()
        else:
            if event.key == "up":
                event.stop()
                inp.focus()

    def dismiss(self, result: Any = None) -> Any:
        if getattr(self, "_dismissed", False):
            return None
        self._dismissed = True
        return super().dismiss(result)

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "rename_input":
            clear_field_error(self, "rename_input")

    def _submit_value(self) -> None:
        inp = self.query_one("#rename_input", Input)
        val = inp.value.strip()
        if self.validator is not None:
            err = self.validator(val)
        else:
            err = None if val else "Name cannot be empty. Enter a name or press Esc to cancel."
        if err:
            focus_first_invalid(self, [FieldValidationIssue("rename_input", err)])
            return
        clear_field_error(self, "rename_input")
        self.dismiss(val)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self._submit_value()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "save":
            self._submit_value()
        else:
            self.dismiss(None)


from cyguide.ui.compat import setup_textual_compat

setup_textual_compat()

_RICH_SHORTCUTS = None


def get_rich_shortcuts():
    global _RICH_SHORTCUTS
    if _RICH_SHORTCUTS is None:
        from cyguide.ui.widgets.markdown import render_markdown

        _RICH_SHORTCUTS = render_markdown(SHORTCUTS_MD.strip(), code_theme="monokai")
    return _RICH_SHORTCUTS


class ShortcutsDialog(ModalScreen):
    """Modal displaying keyboard shortcuts and help."""

    BINDINGS = [
        ("escape", "dismiss", "Close"),
        ("q", "dismiss", "Close"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._opened_at = time.monotonic()
        self._dismissed = False
        self._last_f1_time = 0.0
        self._pending_dismiss_timer = None
        self._is_holding_f1 = False
        self._previous_focus: Any = None

    def compose(self) -> ComposeResult:
        with Vertical(id="shortcuts_dialog"):
            yield Label(
                "Help needs 80 × 24.\nResize or press Esc to close.",
                id="shortcuts_minimum",
                markup=False,
            )
            with Horizontal(id="shortcuts_header_row"):
                yield Label(build_wordmark("  /  Help"), id="shortcuts_header_title", markup=False)
                yield ShortcutHints("[Esc] Close", "[Up/Down] Scroll", id="shortcuts_nav_hint")
            with VerticalScroll(id="shortcuts_scroll"):
                yield Static(get_rich_shortcuts(), id="shortcuts_content")
            with ActionBar(classes="dialog_buttons dialog-actions"):
                yield Button(
                    "Close",
                    variant="primary",
                    id="close_shortcuts",
                    classes="action-primary action-compact",
                )

    def on_mount(self) -> None:
        self._mounted_at = time.monotonic()
        self._apply_responsive_layout(self.size)

        def focus_scroll():
            if self.has_class("too-small"):
                self.set_focus(None)
                return
            try:
                self.query_one("#shortcuts_scroll", VerticalScroll).focus()
            except Exception:
                pass

        self.call_after_refresh(focus_scroll)

    def on_resize(self, event: events.Resize) -> None:
        self._apply_responsive_layout(event.size)

    def _apply_responsive_layout(self, size: Any) -> None:
        was_small = self.has_class("too-small")
        small = size.width < 80 or size.height < 24
        if small and not was_small:
            if self.focused is not None:
                self._previous_focus = self.focused
            self.set_focus(None)
        self.set_class(small, "too-small")
        if small:
            self.set_focus(None)
        elif was_small and not small:
            target = self._previous_focus
            if target is None or not target.is_mounted or not target.display:
                try:
                    target = self.query_one("#shortcuts_scroll", VerticalScroll)
                except Exception:
                    target = None
            if target is not None:
                target.focus()

    def on_unmount(self) -> None:
        if self._pending_dismiss_timer is not None:
            try:
                self._pending_dismiss_timer.stop()
            except Exception:
                pass
            self._pending_dismiss_timer = None

    def dismiss(self, result: Any = None) -> Any:
        if getattr(self, "_dismissed", False):
            return None
        self._dismissed = True
        if self._pending_dismiss_timer is not None:
            try:
                self._pending_dismiss_timer.stop()
            except Exception:
                pass
            self._pending_dismiss_timer = None
        if hasattr(self, "app") and self.app is not None:
            if hasattr(self.app, "record_shortcuts_toggle"):
                self.app.record_shortcuts_toggle()
        return super().dismiss(result)

    def _do_f1_dismiss(self) -> None:
        self._pending_dismiss_timer = None
        self.dismiss()

    def on_key(self, event: events.Key) -> None:
        if event.key in ("escape", "q"):
            event.stop()
            self.dismiss()
            return
        if event.key == "f1":
            event.stop()
            now = time.monotonic()
            dt = now - self._last_f1_time
            self._last_f1_time = now

            # If an F1 repeat arrives quickly (< 100ms), it's part of an active key hold
            if dt < 0.10:
                self._is_holding_f1 = True
                if self._pending_dismiss_timer is not None:
                    self._pending_dismiss_timer.stop()
                    self._pending_dismiss_timer = None
                return

            # If user was actively holding F1 and events just paused slightly, don't dismiss
            if self._is_holding_f1 and dt < 0.25:
                return
            self._is_holding_f1 = False

            # If the dialog just opened within the last 200ms, don't dismiss (protect initial press hold)
            if (now - self._opened_at) < 0.20:
                return

            # Cancel any existing pending timer
            if self._pending_dismiss_timer is not None:
                self._pending_dismiss_timer.stop()

            # Schedule a short 60ms timer to confirm it's a tap and not the start of a repeat burst
            self._pending_dismiss_timer = self.set_timer(0.06, self._do_f1_dismiss)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "close_shortcuts":
            self.dismiss()
