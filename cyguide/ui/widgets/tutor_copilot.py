"""Shared AI Tutor copilot pane and throttled transcript streaming controller."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Label, Static

from cyguide.ui.widgets.markdown import render_markdown
from cyguide.ui.widgets.tutor_composer import TutorComposer
from cyguide.ui.widgets.tutor_transcript import render_tutor_transcript

__all__ = ["TutorCopilotController", "TutorCopilotPane"]


class TutorCopilotController:
    """Coordinate throttled Tutor transcript rendering, status updates, and smart auto-scroll."""

    def __init__(
        self,
        *,
        get_pane: Callable[[], Any],
        get_scroll: Callable[[], Any],
        get_buffer: Callable[[], str],
        set_buffer: Callable[[str], None],
        get_status_label: Callable[[], Any] | None = None,
        throttle_seconds: float = 0.08,
        clock: Callable[[], float] = time.time,
        renderer: Callable[[str], Any] = render_tutor_transcript,
        markdown_renderer: Callable[[str], Any] = render_markdown,
    ) -> None:
        self._get_pane = get_pane
        self._get_scroll = get_scroll
        self._get_buffer = get_buffer
        self._set_buffer = set_buffer
        self._get_status_label = get_status_label
        self.throttle_seconds = throttle_seconds
        self._clock = clock
        self._renderer = renderer
        self._markdown_renderer = markdown_renderer

        self._last_render_time: float = 0.0
        self._placeholder_active: bool = False

    def set_status(self, text: str) -> None:
        """Safely update the optional Tutor status label."""
        if self._get_status_label is None:
            return
        try:
            self._get_status_label().update(text)
        except Exception:
            pass

    @staticmethod
    def _is_at_scroll_end(scroll: Any) -> bool:
        """Return True when the scroll container is at or within 2 rows of the bottom."""
        if getattr(scroll, "is_vertical_scroll_end", False):
            return True
        max_y = getattr(scroll, "max_scroll_y", 0)
        offset = getattr(scroll, "scroll_offset", None)
        offset_y = getattr(offset, "y", 0) if offset is not None else 0
        return (max_y - offset_y) <= 2

    def render_now(
        self,
        *,
        text: str | None = None,
        force_scroll: bool = False,
        smart_scroll: bool = True,
        raw_markdown: bool = False,
    ) -> None:
        """Render the current or provided transcript immediately and update scroll position."""
        content = self._get_buffer() if text is None else text
        renderable = self._markdown_renderer(content) if raw_markdown else self._renderer(content)
        try:
            self._get_pane().update(renderable)
        except asyncio.CancelledError:
            raise
        except Exception:
            pass

        try:
            scroll = self._get_scroll()
            if force_scroll or (smart_scroll and self._is_at_scroll_end(scroll)):
                scroll.scroll_end(animate=False)
        except Exception:
            pass

    def begin_run(
        self,
        header: str,
        *,
        placeholder: str = "",
        status: str | None = None,
    ) -> str:
        """Append a turn or scan-run header, render initial state, and return base buffer."""
        base_buffer = self._get_buffer() + header
        self._set_buffer(base_buffer)
        self._placeholder_active = bool(placeholder)
        if status is not None:
            self.set_status(status)
        preview = base_buffer + placeholder if placeholder else base_buffer
        self.render_now(text=preview, force_scroll=True)
        self._last_render_time = self._clock()
        return base_buffer

    def show_placeholder(
        self,
        placeholder: str,
        *,
        base_buffer: str | None = None,
        status: str | None = "",
        raw_markdown: bool = False,
    ) -> None:
        """Display a transient status placeholder without mutating the underlying buffer."""
        self._placeholder_active = False
        if status is not None:
            self.set_status(status)
        prefix = self._get_buffer() if base_buffer is None else base_buffer
        self.render_now(
            text=prefix + placeholder,
            force_scroll=True,
            raw_markdown=raw_markdown,
        )

    def append_chunk(
        self,
        text: str,
        *,
        base_buffer: str | None = None,
        is_accumulated: bool = False,
        status: str | None = None,
    ) -> bool:
        """Update the transcript buffer and render if the throttle window has elapsed."""
        if base_buffer is not None and is_accumulated:
            new_buffer = base_buffer + text
        else:
            new_buffer = self._get_buffer() + text
        self._set_buffer(new_buffer)
        self._placeholder_active = False
        if status is not None:
            self.set_status(status)

        now = self._clock()
        if now - self._last_render_time > self.throttle_seconds:
            self.render_now(force_scroll=False, smart_scroll=True)
            self._last_render_time = now
            return True
        return False

    def finish_stream(
        self,
        final_text: str | None = None,
        *,
        base_buffer: str | None = None,
        status: str | None = "",
        force_scroll: bool = False,
    ) -> None:
        """Commit final streamed content, update status, and render without throttling."""
        self._placeholder_active = False
        if final_text is not None:
            new_buffer = base_buffer + final_text if base_buffer is not None else final_text
            self._set_buffer(new_buffer)
        if status is not None:
            self.set_status(status)
        self.render_now(force_scroll=force_scroll, smart_scroll=not force_scroll)

    def show_run_error(self, message: str) -> bool:
        """Replace an active scan placeholder with an error/cancellation note."""
        if not self._placeholder_active:
            return False
        self._placeholder_active = False
        self._set_buffer(self._get_buffer() + message)
        self.render_now(force_scroll=True)
        return True


class TutorCopilotPane(Vertical):
    """Reusable AI Tutor copilot pane preserving Learning Mode DOM IDs and classes."""

    DEFAULT_CSS = """
    TutorCopilotPane {
        height: 1fr;
    }
    """

    def __init__(
        self,
        *,
        welcome_markdown: str = "",
        id: str | None = None,
        classes: str = "",
    ) -> None:
        super().__init__(id=id, classes=classes)
        self._welcome_markdown = welcome_markdown

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="explanation_scroll"):
            yield Static(
                render_markdown(self._welcome_markdown),
                id="explanation_text",
            )
        with Vertical(id="tutor_prompt"):
            yield TutorComposer(id="chat_dock")
            with Horizontal(id="tutor_meta"):
                yield Label("No model", id="copilot_model_badge", markup=False)
                yield Label("", id="explanation_status_label")
                yield Button("Send", id="ask_btn", classes="pane_action_btn")

    @property
    def explanation_pane(self) -> Static:
        """Return the Static widget rendering the Tutor transcript."""
        return self.query_one("#explanation_text", Static)

    @property
    def explanation_scroll(self) -> VerticalScroll:
        """Return the scrollable container holding the Tutor transcript."""
        return self.query_one("#explanation_scroll", VerticalScroll)

    @property
    def status_label(self) -> Label:
        """Return the Tutor status label."""
        return self.query_one("#explanation_status_label", Label)

    @property
    def composer(self) -> TutorComposer:
        """Return the TutorComposer input dock."""
        return self.query_one("#chat_dock", TutorComposer)

    @property
    def ask_button(self) -> Button:
        """Return the Send button."""
        return self.query_one("#ask_btn", Button)

    @property
    def model_badge(self) -> Label:
        """Return the copilot model badge label."""
        return self.query_one("#copilot_model_badge", Label)
