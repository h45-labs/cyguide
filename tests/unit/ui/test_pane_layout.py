"""Unit and headless pilot tests for Phase 2 shared responsive pane primitives."""

import pytest
from textual.app import App

from cyguide.ui.compat import setup_textual_compat
from cyguide.ui.screens.learning import DEFAULT_TUTOR_WELCOME_MARKDOWN, LearningModeScreen
from cyguide.ui.styles import STYLESHEET_PATHS
from cyguide.ui.widgets.resizer import (
    PaneSpec,
    clamp_pane_width,
    compute_pane_width_budget,
    resolve_two_pane_layout,
)

setup_textual_compat()


class PaneLayoutTestApp(App):
    CSS_PATH = STYLESHEET_PATHS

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
async def test_learning_reopen_resize_actions_and_width_budget():
    """Verify 80x24 reopen exclusivity, width-budget clamping, and 120x32/132x42 expansion."""
    app = PaneLayoutTestApp()
    async with app.run_test(size=(120, 32)) as pilot:
        screen = app.screen
        config_pane = screen.query_one("#lesson_config_pane")
        center_pane = screen.query_one("#lesson_execution_pane")
        copilot_pane = screen.query_one("#learning_copilot_pane")
        copilot_resizer = screen.query_one("#learning_copilot_resizer")

        # Expanding Tutor with both panes open at 120x32 preserves >= 40 center width
        await pilot.press("ctrl+alt+[", "ctrl+alt+[")
        assert center_pane.region.width >= 40
        assert copilot_pane.region.width == 52
        await pilot.resize_terminal(132, 42)
        assert config_pane.region.width == 32

        # Resize to 80x24: Tutor auto-hides, Config stays visible, center >= 40
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert not config_pane.has_class("collapsed")
        assert copilot_pane.has_class("hidden_sidebar")
        assert copilot_resizer.has_class("hidden")
        assert center_pane.region.width >= 40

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

        # Switch to Config and try expanding config sidebar repeatedly at 80x24
        await pilot.press("ctrl+b")
        await pilot.pause()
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
async def test_can_reach_widget_and_ensure_visible_focus():
    """Verify shared reachability and focus recovery across hidden/collapsed panes."""
    from textual.app import ComposeResult
    from textual.containers import Horizontal, Vertical
    from textual.widgets import Input, Static

    from cyguide.ui.widgets.panes import can_reach_widget, ensure_visible_focus

    class FocusHostApp(App[None]):
        def compose(self) -> ComposeResult:
            with Horizontal(id="main_container"):
                with Vertical(id="left_pane"):
                    yield Input(id="left_input")
                with Vertical(id="center_pane"):
                    yield Input(id="center_input")
                with Vertical(id="right_pane"):
                    yield Input(id="right_input")
            yield Static("Too small", id="too_small_warning")

    app = FocusHostApp()
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause()
        left_pane = app.query_one("#left_pane")
        left_input = app.query_one("#left_input", Input)
        center_input = app.query_one("#center_input", Input)
        right_pane = app.query_one("#right_pane")
        right_input = app.query_one("#right_input", Input)
        container = app.query_one("#main_container")

        assert can_reach_widget(None) is False
        assert can_reach_widget(Input(id="unmounted")) is False
        assert can_reach_widget(left_input) is True

        right_input.focus()
        await pilot.pause()
        focused_id = ensure_visible_focus(
            app.screen,
            container_selector="#main_container",
            fallback_selectors=("#center_input", "#left_input"),
        )
        assert focused_id == "right_input"
        assert app.focused is right_input

        # Collapsing right pane recovers focus to last_focus_id when reachable
        right_pane.add_class("hidden")
        right_pane.display = False
        assert can_reach_widget(right_input) is False
        focused_id = ensure_visible_focus(
            app.screen,
            container_selector="#main_container",
            fallback_selectors=("#center_input", "#left_input"),
            last_focus_id="left_input",
        )
        await pilot.pause()
        assert focused_id == "left_input"
        assert app.focused is left_input

        # Collapsing left pane via class alone also blocks reachability & falls back to center
        left_pane.add_class("collapsed")
        assert can_reach_widget(left_input) is False
        focused_id = ensure_visible_focus(
            app.screen,
            container_selector="#main_container",
            fallback_selectors=("#center_input", "#left_input"),
            last_focus_id="left_input",
        )
        await pilot.pause()
        assert focused_id == "center_input"
        assert app.focused is center_input

        # Hiding container clears focus
        container.display = False
        ensure_visible_focus(
            app.screen,
            container_selector="#main_container",
            fallback_selectors=("#center_input",),
        )
        await pilot.pause()
        assert app.focused is None


@pytest.mark.asyncio
async def test_apply_two_pane_responsive_layout_breakpoints():
    """Verify shared two-pane layout helper enforces breakpoints, widths, and focus recovery."""
    from textual.app import ComposeResult
    from textual.containers import Horizontal, Vertical
    from textual.widgets import Input, Static

    from cyguide.ui.widgets.panes import (
        ResponsivePaneSlot,
        apply_two_pane_responsive_layout,
    )
    from cyguide.ui.widgets.resizer import ResizeHandle

    class TwoPaneHostApp(App[None]):
        def compose(self) -> ComposeResult:
            with Horizontal(id="host_container"):
                with Vertical(id="primary_pane"):
                    yield Input(id="primary_input")
                yield ResizeHandle("primary_pane", side="left", id="primary_handle")
                with Vertical(id="center_pane"):
                    yield Input(id="center_input")
                yield ResizeHandle("secondary_pane", side="right", id="secondary_handle")
                with Vertical(id="secondary_pane"):
                    yield Input(id="secondary_input")
            yield Static("Too small", id="host_warning")

    app = TwoPaneHostApp()
    seen_primary_widths: list[int] = []
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.pause()
        primary_pane = app.query_one("#primary_pane")
        secondary_pane = app.query_one("#secondary_pane")
        secondary_input = app.query_one("#secondary_input", Input)
        center_input = app.query_one("#center_input", Input)
        container = app.query_one("#host_container")
        warning = app.query_one("#host_warning")

        def run_layout(w: int, h: int, priority: str = "primary"):
            return apply_two_pane_responsive_layout(
                app.screen,
                screen_width=w,
                screen_height=h,
                min_screen_width=40,
                min_screen_height=16,
                container_selector="#host_container",
                warning_selector="#host_warning",
                primary=ResponsivePaneSlot(
                    pane_id="primary_pane",
                    handle_id="primary_handle",
                    hidden_class="collapsed",
                    spec=PaneSpec(
                        preferred_width=32, min_width=20, max_width=70, user_visible=True
                    ),
                    on_visible=seen_primary_widths.append,
                ),
                secondary=ResponsivePaneSlot(
                    pane_id="secondary_pane",
                    handle_id="secondary_handle",
                    hidden_class="hidden_sidebar",
                    spec=PaneSpec(
                        preferred_width=44, min_width=26, max_width=80, user_visible=True
                    ),
                ),
                min_center_width=40,
                priority=priority,
                fallback_focus_selectors=("#center_input", "#primary_input"),
            )

        res_132 = run_layout(132, 42)
        assert res_132 is not None and not res_132.too_small
        assert primary_pane.display is True
        assert secondary_pane.display is True
        assert int(primary_pane.styles.width.value) == 32
        assert int(secondary_pane.styles.width.value) == 44
        assert seen_primary_widths[-1] == 32

        # Focus secondary, then shrink to 80x24 -> secondary collapses and focus recovers to center
        secondary_input.focus()
        await pilot.pause()
        res_80 = run_layout(80, 24)
        await pilot.pause()
        assert res_80 is not None and not res_80.too_small
        assert primary_pane.display is True
        assert secondary_pane.display is False
        assert secondary_pane.has_class("hidden_sidebar")
        assert app.focused is center_input

        # Shrink below 40x16 -> container hidden, warning shown, focus cleared
        res_small = run_layout(39, 15)
        await pilot.pause()
        assert res_small is not None and res_small.too_small
        assert container.display is False
        assert warning.display is True
        assert app.focused is None
