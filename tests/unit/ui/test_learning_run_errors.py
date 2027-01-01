"""Regression tests for Tutor pane status updates when a Learning Mode scan is blocked or fails."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from rich.console import Console

from cyguide.pedagogy.learning import ScanStartedEvent
from cyguide.ui.screens.learning import LearningModeScreen


def _render_text(renderable: object) -> str:
    console = Console(width=100, record=True)
    console.print(renderable)
    return console.export_text()


class _FakeTerminal:
    def __init__(self) -> None:
        self.writes: list[str] = []

    def clear(self) -> None:
        self.writes.clear()

    def write(self, text: str) -> None:
        self.writes.append(text)

    def flush(self) -> None:
        pass


class _FakeExplainerPane:
    def __init__(self) -> None:
        self.updates: list[object] = []

    def update(self, content: object) -> None:
        self.updates.append(content)


class _FakeScroll:
    def __init__(self) -> None:
        self.scrolled = 0
        self.is_vertical_scroll_end = True
        self.max_scroll_y = 0
        self.scroll_offset = SimpleNamespace(y=0)

    def scroll_end(self, animate: bool = False) -> None:
        self.scrolled += 1


def _build_screen_harness(error_to_raise: BaseException):
    screen = LearningModeScreen.__new__(LearningModeScreen)
    screen._course_book = None
    screen._get_app = lambda: None

    async def _failing_run_scan(**_kwargs):
        yield ScanStartedEvent(
            run_count=1,
            timestamp="13:26:24",
            cmd_str="nmap scanme.nmap.org",
            header_text="[run #1]\n",
        )
        raise error_to_raise

    screen._session = SimpleNamespace(
        active_tool="nmap",
        active_recipe_idx=None,
        scan_in_progress=False,
        ai_enabled=True,
        explanation_buffer="",
        log_buffer=[],
        run_scan=_failing_run_scan,
    )
    screen._welcome_banner_active = False
    screen._skip_preflight_once = True
    screen.flag_editor = SimpleNamespace(
        get_command_params=lambda: ({"raw_flags": ""}, "scanme.nmap.org")
    )

    terminal = _FakeTerminal()
    explainer_pane = _FakeExplainerPane()
    explainer_scroll = _FakeScroll()
    run_btn = SimpleNamespace(display=True, disabled=False)
    stop_btn = SimpleNamespace(display=False, disabled=True)
    sidebar_ask_btn = SimpleNamespace(display=True, disabled=False)
    recipe_deck = MagicMock()

    widgets = {
        "#raw_output_terminal": terminal,
        "#explanation_text": explainer_pane,
        "#explanation_scroll": explainer_scroll,
        "#run_btn": run_btn,
        "#stop_btn": stop_btn,
        "#sidebar_ask_btn": sidebar_ask_btn,
        "#recipes_scroll": recipe_deck,
    }
    screen.query_one = lambda selector, *_args, **_kwargs: widgets[selector]
    screen.notify = MagicMock()
    screen.reset_ui_after_run = MagicMock()
    return screen, terminal, explainer_pane


@pytest.mark.fast
@pytest.mark.asyncio
async def test_scope_blocked_replaces_running_scan_placeholder_in_tutor():
    screen, terminal, explainer_pane = _build_screen_harness(PermissionError("SCOPE_BLOCKED"))

    await LearningModeScreen.run_scan.__wrapped__(screen)

    assert any("Policy Violation: SCOPE_BLOCKED" in chunk for chunk in terminal.writes)
    assert "Running scan..." not in screen.explanation_buffer
    assert "Scan blocked by security policy: SCOPE_BLOCKED." in screen.explanation_buffer
    assert len(explainer_pane.updates) == 2
    rendered = _render_text(explainer_pane.updates[-1])
    assert "Running scan..." not in rendered
    assert "SCOPE_BLOCKED" in rendered
    screen.reset_ui_after_run.assert_called_once()


@pytest.mark.fast
@pytest.mark.asyncio
async def test_runtime_error_replaces_running_scan_placeholder_in_tutor():
    screen, terminal, explainer_pane = _build_screen_harness(RuntimeError("EXECUTION_FAILED"))

    await LearningModeScreen.run_scan.__wrapped__(screen)

    assert any("Error: EXECUTION_FAILED" in chunk for chunk in terminal.writes)
    assert "Scan failed: EXECUTION_FAILED." in screen.explanation_buffer
    assert len(explainer_pane.updates) == 2
    rendered = _render_text(explainer_pane.updates[-1])
    assert "Running scan..." not in rendered
    assert "EXECUTION_FAILED" in rendered
    screen.reset_ui_after_run.assert_called_once()
