"""Keyboard behaviour shared by terminal action rows and shortcut hints."""

from collections.abc import Awaitable, Callable

from rich.cells import cell_len
from textual import events
from textual.containers import Horizontal
from textual.geometry import Region
from textual.widget import Widget
from textual.widgets import Button, Input, Label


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

    def set_hints(self, *hints: str) -> None:
        self.hints = hints
        width = self.size.width
        if width <= 0:
            self.update("  ·  ".join(hints))
            return
        parts = []
        for hint in hints:
            if cell_len("  ·  ".join([*parts, hint])) > width:
                break
            parts.append(hint)
        self.update("  ·  ".join(parts))

    def on_resize(self, event: events.Resize) -> None:
        self.set_hints(*self.hints)


class InlineRename(Input):
    """Edit a visible name without changing the surrounding layout."""

    def __init__(
        self,
        owner: Widget,
        name: str,
        anchor: Callable[[], Region | None],
        save: Callable[[str], Awaitable[None]],
        on_error: Callable[[str | None], None] | None = None,
    ) -> None:
        super().__init__(value=name, select_on_focus=False, id="inline_rename")
        self.owner = owner
        self.original = name
        self.save_name = save
        self.anchor = anchor
        self.on_error = on_error

    def _align(self, _screen) -> None:
        region = self.anchor()
        if not region or region.width < 1:
            self.remove()
            return
        if self.region.offset != region.offset:
            self.styles.offset = region.offset
        if self.region.width != region.width:
            self.styles.width = region.width

    def on_mount(self) -> None:
        self._align(self.screen)
        self.screen.screen_layout_refresh_signal.subscribe(self, self._align)
        self.focus()
        self.cursor_position = len(self.value)

    def watch_value(self, _value: str) -> None:
        if self.is_mounted and self.on_error is not None:
            self.on_error(None)

    def on_blur(self) -> None:
        if self.on_error is not None:
            self.on_error(None)
        self.remove()

    def on_key(self, event: events.Key) -> None:
        if event.key == "escape":
            event.stop()
            event.prevent_default()
            self.owner.focus()
        elif event.key == "f2":
            event.stop()
            event.prevent_default()

    async def action_submit(self) -> None:
        name = self.value.strip()
        if not name:
            message = "Enter a name or press Esc to cancel."
            if self.on_error is not None:
                self.on_error(message)
            else:
                self.notify(message, severity="warning")
            return
        if name != self.original:
            try:
                await self.save_name(name)
            except ValueError as error:
                if self.on_error is not None:
                    self.on_error(str(error))
                else:
                    self.notify(str(error), severity="error")
                return
        self.owner.focus()
