"""Unit tests for shared ScratchpadController and ScratchpadPane."""

from __future__ import annotations

import asyncio

import pytest
from textual.app import App, ComposeResult
from textual.widgets import Label, TextArea

from cyguide.ui.widgets.scratchpad import ScratchpadController, ScratchpadPane

pytestmark = [pytest.mark.fast, pytest.mark.asyncio]


async def test_scratchpad_controller_guards_and_debounce():
    """Verify load-in-flight guard, empty-buffer gate, 300ms debounce, and toggle cooldown."""
    saved: list[str] = []
    before_saved: list[str] = []

    async def get_notes() -> str:
        return "Loaded note"

    async def save_notes(content: str) -> None:
        saved.append(content)

    controller = ScratchpadController(
        get_notes=get_notes,
        save_notes=save_notes,
        on_before_save=before_saved.append,
        debounce_seconds=0.05,
        rapid_toggle_cooldown=0.2,
    )

    # 1. Load-in-flight guard blocks save
    controller.loading = True
    assert controller.schedule_save("Ignored while loading", immediate=True) is False
    assert saved == []

    # 2. Uninitialized empty buffer guard blocks save
    controller.loading = False
    controller.loaded = False
    assert controller.schedule_save("   ", immediate=True) is False
    assert saved == []

    # 3. Immediate save succeeds once loaded
    controller.loaded = True
    assert controller.schedule_save("Immediate text", immediate=True) is True
    await asyncio.sleep(0)
    assert before_saved == ["Immediate text"]
    assert saved == ["Immediate text"]

    # 4. Rapid changes debounce to latest content
    saved.clear()
    controller.schedule_save("Draft 1", immediate=False)
    controller.schedule_save("Draft 2", immediate=False)
    controller.schedule_save("Final", immediate=False)
    assert saved == []
    await asyncio.sleep(0.08)
    assert saved == ["Final"]

    # 5. Rapid toggle cooldown
    assert controller.can_toggle(10.0) is True
    assert controller.can_toggle(10.1) is False
    assert controller.can_toggle(10.25) is True


async def test_scratchpad_pane_preserves_ids_and_loads_async():
    """Verify ScratchpadPane preserves DOM IDs/classes and loads notes via controller."""

    class ScratchpadHostApp(App[None]):
        def compose(self) -> ComposeResult:
            yield ScratchpadPane(
                id="scratchpad_pane",
                classes="hidden",
                show_header=True,
                label_id="scratchpad_label",
                textarea_id="scratchpad_textarea",
            )
            yield ScratchpadPane(
                id="learning_scratchpad_pane",
                show_header=False,
                textarea_id="learning_scratchpad_textarea",
            )

    app = ScratchpadHostApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        power_pane = app.query_one("#scratchpad_pane", ScratchpadPane)
        assert power_pane.has_class("hidden")
        assert app.query_one("#scratchpad_label", Label) is not None
        power_ta = app.query_one("#scratchpad_textarea", TextArea)
        assert power_ta.show_line_numbers is True

        learning_ta = app.query_one("#learning_scratchpad_textarea", TextArea)
        assert learning_ta.show_line_numbers is True

        controller = ScratchpadController(
            get_notes=lambda: _async_return("Initial from store"),
            save_notes=lambda _c: _async_return(None),
        )
        await controller.load_into(power_ta)
        assert power_ta.text == "Initial from store"
        assert controller.loaded is True
        assert controller.loading is False


async def _async_return(value):
    return value
