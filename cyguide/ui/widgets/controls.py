"""Keyboard behaviour shared by terminal action rows and shortcut hints."""

from rich.cells import cell_len
from textual import events
from textual.containers import Horizontal
from textual.widgets import Button, Label


class ActionBar(Horizontal):
    """Keep horizontal movement inside a row of available actions."""

    def on_key(self, event: events.Key) -> None:
        if event.key not in ("left", "right"):
            return
        buttons = [b for b in self.query(Button) if b.display and b.visible and not b.disabled]
        focused = self.screen.focused
        if focused not in buttons:
            return
        event.stop()
        event.prevent_default()
        index = buttons.index(focused) + (1 if event.key == "right" else -1)
        if 0 <= index < len(buttons):
            buttons[index].focus()


class ShortcutHints(Label):
    """Show as many whole key/action pairs as fit, in priority order."""

    def __init__(self, *hints: str, id: str):
        self.hints = hints
        super().__init__("  ·  ".join(hints), id=id, markup=False)

    def on_resize(self, event: events.Resize) -> None:
        parts = []
        for hint in self.hints:
            if cell_len("  ·  ".join([*parts, hint])) > event.size.width:
                break
            parts.append(hint)
        self.update("  ·  ".join(parts))
