"""Shared scratchpad widget and debounced persistence controller."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Label, TextArea


class ScratchpadController:
    """Coordinate load-in-flight guards, debounced saves, and rapid-toggle protection."""

    def __init__(
        self,
        *,
        get_notes: Callable[[], Awaitable[str | None]],
        save_notes: Callable[[str], Awaitable[None]],
        on_before_save: Callable[[str], None] | None = None,
        dispatch_save: Callable[[str], Any] | None = None,
        debounce_seconds: float = 0.3,
        rapid_toggle_cooldown: float = 0.2,
    ) -> None:
        self._get_notes = get_notes
        self._save_notes = save_notes
        self._on_before_save = on_before_save
        self._dispatch_save = dispatch_save
        self.debounce_seconds = debounce_seconds
        self.rapid_toggle_cooldown = rapid_toggle_cooldown

        self.loading: bool = False
        self.loaded: bool = False
        self._debounce_timer: asyncio.TimerHandle | None = None
        self._last_toggle_time: float = 0.0

    def can_toggle(self, now: float | None = None) -> bool:
        """Return True if enough time has elapsed since the previous toggle."""
        if now is None:
            try:
                now = asyncio.get_event_loop().time()
            except RuntimeError:
                now = 0.0
        if now > 0 and (now - self._last_toggle_time) < self.rapid_toggle_cooldown:
            return False
        self._last_toggle_time = now
        return True

    async def load_into(self, text_area: TextArea) -> None:
        """Fetch notes via the async adapter and populate the TextArea safely."""
        self.loading = True
        try:
            content = await self._get_notes()
            try:
                text_area.load_text(content or "")
                self.loaded = True
            except Exception:
                pass
        finally:
            self.loading = False

    def handle_text_changed(self, text_area: TextArea) -> None:
        """Mark buffer as initialized and schedule a debounced save on user edits."""
        if self.loading:
            return
        self.loaded = True
        self.schedule_save(text_area.text, immediate=False)

    def schedule_save(self, content: str, *, immediate: bool = False) -> bool:
        """Persist notes immediately (async) or after the debounce window."""
        if self.loading:
            return False
        if not self.loaded and not content.strip():
            return False

        if self._on_before_save is not None:
            self._on_before_save(content)

        self.cancel_pending()

        if immediate:
            self._trigger_save(content)
            return True

        loop = asyncio.get_event_loop()
        self._debounce_timer = loop.call_later(
            self.debounce_seconds, lambda: self._trigger_save(content)
        )
        return True

    def cancel_pending(self) -> None:
        """Cancel any pending debounced save timer."""
        if self._debounce_timer is not None:
            self._debounce_timer.cancel()
            self._debounce_timer = None

    def _trigger_save(self, content: str) -> None:
        if self._dispatch_save is not None:
            self._dispatch_save(content)
            return
        asyncio.create_task(self._run_save(content))

    async def _run_save(self, content: str) -> None:
        try:
            await self._save_notes(content)
        except Exception:
            pass


class ScratchpadPane(Vertical):
    """Reusable markdown scratchpad pane preserving screen-specific DOM IDs and classes."""

    DEFAULT_CSS = """
    ScratchpadPane {
        height: 1fr;
    }
    """

    def __init__(
        self,
        *,
        id: str | None = None,
        classes: str = "",
        show_header: bool = True,
        title: str = "◆ SCRATCHPAD",
        label_id: str = "scratchpad_label",
        textarea_id: str = "scratchpad_textarea",
    ) -> None:
        super().__init__(id=id, classes=classes)
        self._show_header = show_header
        self._title = title
        self._label_id = label_id
        self._textarea_id = textarea_id

    def compose(self) -> ComposeResult:
        if self._show_header:
            with Horizontal(classes="pane_header"):
                yield Label(self._title, id=self._label_id, classes="pane_title")
        yield TextArea(
            id=self._textarea_id,
            show_line_numbers=True,
            language="markdown",
            theme="cyguide",
        )

    @property
    def textarea(self) -> TextArea:
        """Return the underlying TextArea widget."""
        return self.query_one(f"#{self._textarea_id}", TextArea)
