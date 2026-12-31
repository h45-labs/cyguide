"""Unit and headless pilot tests for Phase 2 shared responsive pane primitives."""

from pathlib import Path

import pytest
from textual.app import App

from cyguide.ui.compat import setup_textual_compat
from cyguide.ui.screens.learning import DEFAULT_TUTOR_WELCOME_MARKDOWN, LearningModeScreen
from cyguide.ui.widgets.resizer import (
    PaneSpec,
    clamp_pane_width,
    compute_pane_width_budget,
    resolve_two_pane_layout,
)

setup_textual_compat()


class PaneLayoutTestApp(App):
    CSS_PATH = str(Path(__file__).resolve().parents[3] / "cyguide" / "ui" / "style.css")

    def __init__(self, settings: dict | None = None, **kwargs):
        super().__init__(**kwargs)
        self.settings = dict(settings or {})

    def save_settings(self, updates: dict) -> None:
        self.settings.update(updates)

    def on_mount(self) -> None:
        self.push_screen(LearningModeScreen())


def test_width_budget_helpers():
    """Verify generic width-budget computation and clamping preserve center width."""
    assert compute_pane_width_budget(80, min_center_width=40, resizer_width=1) == 39
    assert compute_pane_width_budget(120, min_center_width=40, other_reserved_width=33) == 46
    assert compute_pane_width_budget(30, min_center_width=40, resizer_width=1) == 0

    # At 80 cols with no other pane, max usable sidebar width is 39
    assert (
        clamp_pane_width(48, screen_width=80, min_size=20, max_size=70, min_center_width=40) == 39
    )
    # Respects min_size floor
    assert (
        clamp_pane_width(12, screen_width=80, min_size=20, max_size=70, min_center_width=40) == 20
    )
    # Respects max_size ceiling when screen is wide
    assert (
        clamp_pane_width(90, screen_width=160, min_size=20, max_size=70, min_center_width=40) == 70
    )


def test_resolve_two_pane_layout_80_and_growth():
    """Verify Tutor hides first at 80 cols, config hides if narrower, and both restore on growth."""
    primary = PaneSpec(preferred_width=32, min_width=20, max_width=70, user_visible=True)
    secondary = PaneSpec(preferred_width=44, min_width=26, max_width=80, user_visible=True)

    # 80 cols: Tutor (secondary) auto-hidden first, config visible, center >= 40
    d80 = resolve_two_pane_layout(80, primary=primary, secondary=secondary)
    assert d80.primary.visible is True
    assert d80.primary.auto_hidden is False
    assert d80.primary.width == 32
    assert d80.secondary.visible is False
    assert d80.secondary.auto_hidden is True
    assert d80.center_width >= 40

    # 80 cols with secondary prioritized (reopened): config auto-hidden, Tutor clamped to 39
    d80_sec = resolve_two_pane_layout(
        80, primary=primary, secondary=secondary, priority="secondary"
    )
    assert d80_sec.primary.visible is False
    assert d80_sec.primary.auto_hidden is True
    assert d80_sec.secondary.visible is True
    assert d80_sec.secondary.width == 39
    assert d80_sec.center_width >= 40

    # 55 cols: even config cannot fit with >= 40 center, so both auto-hide
    d55 = resolve_two_pane_layout(55, primary=primary, secondary=secondary)
    assert d55.primary.visible is False
    assert d55.primary.auto_hidden is True
    assert d55.secondary.visible is False
    assert d55.secondary.auto_hidden is True
    assert d55.center_width == 55

    # Growth to 140 cols: both restore to preferred widths
    d140 = resolve_two_pane_layout(140, primary=primary, secondary=secondary)
    assert d140.primary.visible is True
    assert d140.primary.width == 32
    assert d140.secondary.visible is True
    assert d140.secondary.width == 44
    assert d140.center_width == 62

    # User-hidden primary stays hidden on growth
    hidden_primary = PaneSpec(preferred_width=32, min_width=20, max_width=70, user_visible=False)
    d140_user_hidden = resolve_two_pane_layout(140, primary=hidden_primary, secondary=secondary)
    assert d140_user_hidden.primary.visible is False
    assert d140_user_hidden.primary.auto_hidden is False
    assert d140_user_hidden.secondary.visible is True
    assert d140_user_hidden.secondary.width == 44


@pytest.mark.asyncio
async def test_learning_80x24_hides_tutor_keeps_center_40():
    """At 80x24, Tutor auto-hides first so central lesson/output stays >= 40 columns."""
    app = PaneLayoutTestApp()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        screen = app.screen
        config_pane = screen.query_one("#lesson_config_pane")
        center_pane = screen.query_one("#lesson_execution_pane")
        copilot_pane = screen.query_one("#learning_copilot_pane")
        copilot_resizer = screen.query_one("#learning_copilot_resizer")

        assert not config_pane.has_class("collapsed")
        assert copilot_pane.has_class("hidden_sidebar")
        assert copilot_resizer.has_class("hidden")
        assert center_pane.region.width >= 40


@pytest.mark.asyncio
async def test_learning_reopen_optional_panes_at_most_one_at_80x24():
    """Keyboard reopening Tutor/Config at 80x24 keeps at most one optional pane and center >= 40."""
    app = PaneLayoutTestApp()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        screen = app.screen
        config_pane = screen.query_one("#lesson_config_pane")
        center_pane = screen.query_one("#lesson_execution_pane")
        copilot_pane = screen.query_one("#learning_copilot_pane")

        # Reopen Tutor via Ctrl+Alt+B -> Tutor opens, Config auto-hides
        await pilot.press("ctrl+alt+b")
        await pilot.pause()
        assert not copilot_pane.has_class("hidden_sidebar")
        assert config_pane.has_class("collapsed")
        assert center_pane.region.width >= 40

        # Reopen Config via Ctrl+B -> Config opens, Tutor auto-hides
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert not config_pane.has_class("collapsed")
        assert copilot_pane.has_class("hidden_sidebar")
        assert center_pane.region.width >= 40

        # Reopen Tutor via Ctrl+I -> Tutor opens, Config auto-hides
        await pilot.press("ctrl+i")
        await pilot.pause()
        assert not copilot_pane.has_class("hidden_sidebar")
        assert config_pane.has_class("collapsed")
        assert center_pane.region.width >= 40


@pytest.mark.asyncio
async def test_learning_narrow_hides_both_and_restores_on_growth():
    """Shrinking to 55x24 hides both panes; growing to 140x40 restores preferred widths & visibility."""
    app = PaneLayoutTestApp(settings={"learning_sidebar_width": 30, "learning_copilot_width": 46})
    async with app.run_test(size=(55, 24)) as pilot:
        await pilot.pause()
        screen = app.screen
        config_pane = screen.query_one("#lesson_config_pane")
        center_pane = screen.query_one("#lesson_execution_pane")
        copilot_pane = screen.query_one("#learning_copilot_pane")

        assert config_pane.has_class("collapsed")
        assert copilot_pane.has_class("hidden_sidebar")
        assert center_pane.region.width >= 40

        # Grow terminal to 140x40 -> both restore to preferred widths
        await pilot.resize_terminal(140, 40)
        await pilot.pause()
        assert not config_pane.has_class("collapsed")
        assert not copilot_pane.has_class("hidden_sidebar")
        assert int(config_pane.styles.width.value) == 30
        assert int(copilot_pane.styles.width.value) == 46
        assert center_pane.region.width >= 40

        # User manually hides Config with Ctrl+B, shrinks to 80x24, then grows back to 140x40
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert config_pane.has_class("collapsed")

        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        await pilot.resize_terminal(140, 40)
        await pilot.pause()

        # Config must stay hidden because user explicitly hid it; Tutor stays visible
        assert config_pane.has_class("collapsed")
        assert not copilot_pane.has_class("hidden_sidebar")


@pytest.mark.asyncio
async def test_learning_resize_actions_honor_width_budget():
    """Keyboard sidebar/copilot expand actions respect the width budget so center stays >= 40."""
    app = PaneLayoutTestApp()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        screen = app.screen
        config_pane = screen.query_one("#lesson_config_pane")
        center_pane = screen.query_one("#lesson_execution_pane")
        copilot_pane = screen.query_one("#learning_copilot_pane")

        # Try expanding config sidebar repeatedly at 80x24
        for _ in range(5):
            await pilot.press("ctrl+]")
            await pilot.pause()
        assert int(config_pane.styles.width.value) <= 39
        assert center_pane.region.width >= 40

        # Switch to Tutor and try expanding copilot repeatedly at 80x24
        await pilot.press("ctrl+alt+b")
        await pilot.pause()
        for _ in range(5):
            await pilot.press("ctrl+alt+[")
            await pilot.pause()
        assert int(copilot_pane.styles.width.value) <= 39
        assert center_pane.region.width >= 40


def test_shortcut_hints_are_clear():
    """Verify shortcut hints for Sidebar/Config and Copilot/Tutor are documented."""
    assert "Ctrl+B" in DEFAULT_TUTOR_WELCOME_MARKDOWN
    assert "Ctrl+Alt+B" in DEFAULT_TUTOR_WELCOME_MARKDOWN
    assert "Ctrl+I" in DEFAULT_TUTOR_WELCOME_MARKDOWN
    assert "F6" in DEFAULT_TUTOR_WELCOME_MARKDOWN
    binding_actions = {
        b[1] if isinstance(b, tuple) else b.action for b in LearningModeScreen.BINDINGS
    }
    assert "toggle_sidebar" in binding_actions
    assert "toggle_copilot" in binding_actions
    assert "focus_tutor" in binding_actions


@pytest.mark.asyncio
async def test_expanding_tutor_with_both_panes_open_preserves_lesson_width():
    app = PaneLayoutTestApp()
    async with app.run_test(size=(120, 32)) as pilot:
        screen = app.screen
        await pilot.press("ctrl+alt+[", "ctrl+alt+[")
        assert screen.query_one("#lesson_execution_pane").region.width >= 40
        assert screen.query_one("#learning_copilot_pane").region.width == 52
        await pilot.resize_terminal(132, 42)
        assert screen.query_one("#lesson_config_pane").region.width == 32
