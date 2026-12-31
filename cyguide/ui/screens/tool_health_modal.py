"""Modal dialog for viewing system and security tool health status."""

import asyncio
from typing import Any, Dict, List, Optional, Tuple

from textual import events, work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Label, ListItem, ListView, Static

from cyguide.coordination.diagnostics import INSTALLATION_HINTS
from cyguide.ui.presentation import build_wordmark
from cyguide.ui.widgets.controls import ShortcutHints


class ToolHealthModal(ModalScreen[None]):
    """Modal dialog displaying comprehensive tool health and diagnostics."""

    BINDINGS = [
        ("escape", "dismiss_modal", "Close"),
        ("q", "dismiss_modal", "Close"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._tool_entries: List[Tuple[str, Dict[str, Any]]] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="tool_health_card"):
            with Horizontal(id="tool_health_header_row"):
                yield Label(
                    build_wordmark("  /  Tool Health"),
                    id="tool_health_header_title",
                    markup=False,
                )
                yield ShortcutHints("[Esc] Close", "[Left] Palette", id="tool_health_nav_hint")

            yield Label("", id="tool_health_summary_label")

            with Vertical(id="tool_health_list_container"):
                yield ListView(id="tool_health_items")

            with Vertical(id="tool_health_detail"):
                yield Label("", id="tool_health_detail_title", markup=False)
                with VerticalScroll(id="tool_health_detail_scroll"):
                    yield Static("", id="tool_health_recovery_hint", markup=False)

            with Horizontal(classes="dialog_buttons"):
                yield Button("Close", classes="action-compact", id="close_btn")

    def on_mount(self) -> None:
        cached = getattr(self.app, "_cached_tool_health", None)
        if cached:
            self.run_worker(self.apply_health(cached))
        self.refresh_health()

        def focus_items():
            try:
                items = self.query_one("#tool_health_items", ListView)
                items.focus()
                if items.children:
                    items.index = 0
            except Exception:
                pass

        self.call_after_refresh(focus_items)

    def on_key(self, event: events.Key) -> None:
        if event.key == "left":
            event.stop()
            self.dismiss()
            self.app.last_palette_highlight = "Tool Health"
            self.app.action_command_palette(preserve_highlight=True)
        elif event.key == "right":
            event.stop()
            try:
                items = self.query_one("#tool_health_items", ListView)
                close_btn = self.query_one("#close_btn", Button)
                if items.has_focus:
                    close_btn.focus()
                else:
                    items.focus()
            except Exception:
                pass
        elif event.key == "escape":
            event.stop()
            self.dismiss()

    async def on_tool_health_changed(self, event: Any) -> None:
        """Handle real-time tool health changes broadcast while modal is open."""
        await self.apply_health(event.health)

    async def on_cy_guide_app_tool_health_changed(self, event: Any) -> None:
        """Fallback handler for nested event class names."""
        await self.apply_health(event.health)

    @work(exclusive=True, group="tool_health_modal")
    async def refresh_health(self) -> None:
        health = await asyncio.to_thread(self.app.check_and_update_tool_health)
        await self.apply_health(health)

    async def apply_health(self, health: dict) -> None:
        try:
            summary_label = self.query_one("#tool_health_summary_label", Label)
            item_list = self.query_one("#tool_health_items", ListView)
        except Exception:
            return

        total = len(health)
        issues = [info for info in health.values() if not info.get("healthy", False)]

        if not issues:
            summary_label.update(f"● All {total} registered tools are operational and available.")
            summary_label.set_class(True, "summary_green")
            summary_label.set_class(False, "summary_red")
        else:
            summary_label.update(
                f"▲ {len(issues)} issue(s) detected across {total} registered tools."
            )
            summary_label.set_class(True, "summary_red")
            summary_label.set_class(False, "summary_green")

        await item_list.clear()
        self._tool_entries = sorted(health.items())

        for name, info in self._tool_entries:
            if info.get("status") == "ok":
                status_glyph = "● Ready"
                desc = info.get("binary") or "PATH"
                classes = "tool_status_row status_ok"
            elif info.get("status") == "missing":
                status_glyph = "× Missing"
                desc = "Not Available"
                classes = "tool_status_row status_missing"
            else:
                status_glyph = "▲ Error"
                desc = info.get("message", "Error")
                classes = "tool_status_row status_error"

            content = f"{name:<12} {status_glyph:<12} {desc}"
            item_list.append(ListItem(Static(content, classes=classes, markup=False)))

        if isinstance(item_list, ListView) and self._tool_entries and item_list.index is None:
            item_list.index = 0
        raw_index = getattr(item_list, "index", None)
        idx = raw_index if isinstance(raw_index, int) else (0 if self._tool_entries else None)
        self._update_tool_detail(idx)

    def _update_tool_detail(self, index: Optional[int]) -> None:
        """Update the detail/recovery section for the highlighted tool."""
        try:
            title_label = self.query_one("#tool_health_detail_title", Label)
            hint_label = self.query_one("#tool_health_recovery_hint", Static)
        except Exception:
            return

        if not self._tool_entries or index is None or not (0 <= index < len(self._tool_entries)):
            title_label.update("No tools registered.")
            hint_label.update("Check your Ether tool registry or Settings → Tools.")
            return

        name, info = self._tool_entries[index]
        status = info.get("status")
        if status == "missing":
            title_label.update(
                f"{name} — Not found on PATH (offline lessons & theory remain available)"
            )
            install_hint = info.get("hint") or INSTALLATION_HINTS.get(name)
            if install_hint:
                hint_label.update(
                    f"Install: {install_hint}\nOr set a custom tools path in Settings → Tools."
                )
            else:
                hint_label.update(
                    "Install the binary on PATH or set a custom tools path in Settings → Tools."
                )
        elif status == "error":
            title_label.update(f"{name} — {info.get('message', 'Plugin error')}")
            hint_label.update(info.get("hint") or "Check tool manifest and adapter.")
        else:
            title_label.update(f"{name} — Ready ({info.get('binary') or 'PATH'})")
            hint_label.update("All scan recipes and live execution are available.")

        try:
            self.query_one("#tool_health_detail_scroll", VerticalScroll).scroll_y = 0
        except Exception:
            pass

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if event.list_view.id != "tool_health_items":
            return
        idx = event.list_view.index
        if idx is None and event.item is not None:
            try:
                idx = list(event.list_view.children).index(event.item)
            except ValueError:
                idx = None
        self._update_tool_detail(idx)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "close_btn":
            self.dismiss()

    def action_dismiss_modal(self) -> None:
        self.dismiss()
