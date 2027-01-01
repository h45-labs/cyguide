"""Command palette widget and system commands provider for CyGuide."""

from typing import Any

from textual import events
from textual.app import ComposeResult
from textual.command import (
    CommandInput,
    CommandList,
    CommandPalette,
    DiscoveryHit,
    Hits,
    SearchIcon,
)
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.system_commands import SystemCommandsProvider
from textual.widgets import Button, Label, LoadingIndicator

from cyguide.ui.presentation import build_wordmark
from cyguide.ui.widgets.controls import ShortcutHints


class ToolHealthChanged(Message):
    """Event emitted when tool health status changes."""

    def __init__(self, health: dict) -> None:
        super().__init__()
        self.health = health


class CyGuideSystemCommandsProvider(SystemCommandsProvider):
    """Command palette provider that preserves natural menu order without alphabetical sorting."""

    async def discover(self) -> Hits:
        for name, help_text, callback, discover in self.app.get_system_commands(self.screen):
            if discover:
                yield DiscoveryHit(
                    name,
                    callback,
                    help=help_text,
                )


class CyGuideCommandInput(CommandInput):
    """Command input that delegates left/right arrow navigation to the palette."""

    def action_cursor_right(self, select: bool = False) -> None:
        if self.cursor_position >= len(self.value) and not self._suggestion:
            palette = self.screen
            if isinstance(palette, CyGuideCommandPalette):
                palette.handle_right_arrow()
                return
        super().action_cursor_right(select)

    def action_cursor_left(self, select: bool = False) -> None:
        if self.cursor_position <= 0 and not self.value:
            palette = self.screen
            if isinstance(palette, CyGuideCommandPalette):
                palette.handle_left_arrow()
                return
        super().action_cursor_left(select)


class CyGuideCommandPalette(CommandPalette):
    """Command palette with left/right arrow sub-menu navigation and highlight memory."""

    def __init__(
        self,
        providers=None,
        *,
        placeholder: str = "Search for commands…",
        is_sub_palette: bool = False,
        parent_action=None,
        name: str | None = None,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        super().__init__(
            providers=providers,
            placeholder=placeholder,
            name=name,
            id=id,
            classes=classes,
        )
        self.is_sub_palette = is_sub_palette
        self.parent_action = parent_action
        self._previous_focus: Any = None

    def compose(self) -> ComposeResult:
        with Vertical(id="--container"):
            yield Label(
                "Command Palette needs 80 × 24.\nResize or press Esc to close.",
                id="palette_minimum",
                markup=False,
            )
            with Horizontal(id="palette_header_row"):
                yield Label(
                    build_wordmark("  /  Command Palette"),
                    id="palette_header_title",
                    markup=False,
                )
                yield ShortcutHints(
                    "[Esc] Close",
                    "[Up/Down] Select",
                    "[Right] Open",
                    id="palette_nav_hint",
                )
            with Horizontal(id="--input"):
                yield SearchIcon()
                yield CyGuideCommandInput(placeholder=self._placeholder, select_on_focus=False)
                if not self.run_on_select:
                    yield Button("\u25b6")
            with Vertical(id="--results"):
                yield CommandList()
                yield Label(
                    "No matching commands. Press Esc to close or clear your search.",
                    id="palette_empty_label",
                    classes="hidden",
                    markup=False,
                )
                yield LoadingIndicator()

    def _refresh_command_list(
        self, command_list: CommandList, commands: list, clear_current: bool
    ) -> None:
        super()._refresh_command_list(
            command_list, commands, clear_current
        )  # codeguard: ignore[PRIVATE_STATE_LEAK,PRIVATE_STATE_LEAK_REGEX]
        try:
            empty_label = self.query_one("#palette_empty_label", Label)
            cmd_input = self.query_one(CyGuideCommandInput)
            has_query = bool(cmd_input.value.strip())
            empty_label.set_class(
                not (has_query and command_list.option_count == 0),
                "hidden",
            )
        except Exception:
            pass
        last = getattr(self.app, "last_palette_highlight", None)
        if last is not None and command_list.option_count > 0:
            if isinstance(last, int) and 0 <= last < command_list.option_count:
                command_list.highlighted = last
            elif isinstance(last, str):
                for i, o in enumerate(command_list.options):
                    if last.lower() in str(o.prompt).lower():
                        command_list.highlighted = i
                        break

    def on_mount(self) -> None:
        self._apply_responsive_layout(self.size)

        def sync_focus() -> None:
            if self.has_class("too-small"):
                self.set_focus(None)

        self.call_after_refresh(sync_focus)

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
                    target = self.query_one(CyGuideCommandInput)
                except Exception:
                    target = None
            if target is not None:
                target.focus()

    def handle_right_arrow(self) -> None:
        if self.has_class("too-small"):
            return
        try:
            command_list = self.query_one(CommandList)
            if command_list.option_count > 0:
                if command_list.highlighted is None:
                    command_list.highlighted = 0
                opt = command_list.options[command_list.highlighted]
                prompt_str = str(opt.prompt)
                clean_title = prompt_str.split("  ")[0].strip()
                self.app.last_palette_highlight = clean_title
                self.app.navigating_sub_palette = True
                self._action_command_list("select")
        except Exception:
            pass

    def handle_left_arrow(self) -> None:
        if self.has_class("too-small"):
            return
        if self.is_sub_palette:
            self.dismiss()
            if self.parent_action is not None:
                self.parent_action()
            else:
                self.app.action_command_palette(preserve_highlight=True)
        else:
            self._action_escape()

    def on_unmount(self) -> None:
        if not self.is_sub_palette and not getattr(self.app, "navigating_sub_palette", False):
            self.app.last_palette_highlight = None

    async def on_tool_health_changed(self, event: Any) -> None:
        """Refresh command list in real time when tool health status changes."""
        try:
            cmd_input = self.query_one(CyGuideCommandInput)
            self._search_for(cmd_input.value)
        except Exception:
            pass

    async def on_cy_guide_app_tool_health_changed(self, event: Any) -> None:
        await self.on_tool_health_changed(event)

    def on_key(self, event: events.Key) -> None:
        if self.has_class("too-small"):
            if event.key in ("right", "left", "up", "down", "enter", "pageup", "pagedown"):
                event.stop()
            return
        if event.key == "right":
            event.stop()
            self.handle_right_arrow()
        elif event.key == "left":
            event.stop()
            self.handle_left_arrow()
