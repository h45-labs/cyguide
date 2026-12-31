"""Interactive edge resizer widget and shared responsive width-budget primitives."""

from dataclasses import dataclass
from typing import Optional

from rich.text import Text
from textual import events
from textual.binding import Binding
from textual.message import Message
from textual.widget import Widget

DEFAULT_MIN_CENTER_WIDTH = 40


@dataclass(frozen=True)
class PaneSpec:
    """Configuration for an optional side pane in a responsive split layout."""

    preferred_width: int
    min_width: int
    max_width: int
    user_visible: bool = True
    resizer_width: int = 1


@dataclass(frozen=True)
class PaneDecision:
    """Resolved visibility and width for a single optional side pane."""

    visible: bool
    width: int
    auto_hidden: bool


@dataclass(frozen=True)
class TwoPaneLayoutDecision:
    """Resolved layout for primary (config) and secondary (tutor) side panes."""

    primary: PaneDecision
    secondary: PaneDecision
    center_width: int


def compute_pane_width_budget(
    screen_width: int,
    *,
    min_center_width: int = DEFAULT_MIN_CENTER_WIDTH,
    other_reserved_width: int = 0,
    resizer_width: int = 1,
) -> int:
    """Return the maximum width available for a side pane while protecting center width."""
    available = int(screen_width) - min_center_width - other_reserved_width - resizer_width
    return max(0, available)


def clamp_pane_width(
    desired_width: int,
    *,
    screen_width: int,
    min_size: int,
    max_size: int,
    min_center_width: int = DEFAULT_MIN_CENTER_WIDTH,
    other_reserved_width: int = 0,
    resizer_width: int = 1,
) -> int:
    """Clamp a desired pane width to [min_size, min(max_size, width_budget)]."""
    budget = compute_pane_width_budget(
        screen_width,
        min_center_width=min_center_width,
        other_reserved_width=other_reserved_width,
        resizer_width=resizer_width,
    )
    effective_max = min(max_size, max(min_size, budget))
    return max(min_size, min(int(desired_width), effective_max))


def resolve_two_pane_layout(
    screen_width: int,
    *,
    primary: PaneSpec,
    secondary: PaneSpec,
    min_center_width: int = DEFAULT_MIN_CENTER_WIDTH,
    priority: str = "primary",
) -> TwoPaneLayoutDecision:
    """Reserve minimums first, then grant spare columns in the requested order."""
    remaining = max(0, screen_width - min_center_width)
    panes = {"primary": primary, "secondary": secondary}
    order = ("secondary", "primary") if priority == "secondary" else ("primary", "secondary")
    visible = set()
    for name in order:
        pane = panes[name]
        minimum = pane.min_width + pane.resizer_width
        if pane.user_visible and minimum <= remaining:
            remaining -= minimum
            visible.add(name)

    decisions = {}
    center = screen_width
    for name in order:
        pane = panes[name]
        width = max(pane.min_width, min(pane.preferred_width, pane.max_width))
        if name in visible:
            width = min(width, pane.min_width + remaining)
            remaining -= width - pane.min_width
            center -= width + pane.resizer_width
        decisions[name] = PaneDecision(
            name in visible, width, pane.user_visible and name not in visible
        )
    return TwoPaneLayoutDecision(decisions["primary"], decisions["secondary"], center)


# Terminals report brackets either literally or by their Textual key names.
SIDEBAR_BINDINGS = [
    Binding(f"{modifier}+{key}", action, label, show=False, priority=True)
    for modifier in ("ctrl", "alt")
    for action, label, keys in (
        (
            "shrink_sidebar",
            "Shrink Sidebar",
            ("[", "{", "left_square_bracket", "left_curly_bracket", "shift+left_square_bracket"),
        ),
        (
            "expand_sidebar",
            "Expand Sidebar",
            ("]", "}", "right_square_bracket", "right_curly_bracket", "shift+right_square_bracket"),
        ),
    )
    for key in keys
]


class ResizeHandle(Widget):
    """A vertical edge handle that can be clicked or dragged to resize an adjacent pane."""

    class Resized(Message):
        """Posted when a pane is resized by dragging."""

        def __init__(self, target_id: str, new_size: int) -> None:
            super().__init__()
            self.target_id = target_id
            self.new_size = new_size

    DEFAULT_CSS = """
    ResizeHandle {
        width: 1;
        height: 100%;
        background: transparent;
        color: #1f1f26;
        content-align: center middle;
        pointer: ew-resize;
    }
    ResizeHandle:hover {
        background: #1a1a20;
        color: #38bdf8;
    }
    ResizeHandle.-dragging {
        background: #38bdf8;
        color: #0b0b0e;
    }
    """

    def __init__(
        self,
        target_id: str,
        side: str = "left",
        min_size: int = 16,
        max_size: int = 70,
        setting_key: Optional[str] = None,
        char: str = "│",
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.target_id = target_id
        self.side = side  # 'left' (target is left of handle) or 'right' (target is right of handle)
        self.min_size = min_size
        self.max_size = max_size
        self.setting_key = setting_key
        self.char = char
        self._dragging: bool = False
        self._start_x: int = 0
        self._start_width: int = 0

    def render(self) -> Text:
        height = max(1, self.size.height or 1)
        return Text("\n".join([self.char] * height))

    def _get_target_widget(self) -> Optional[Widget]:
        try:
            return self.screen.query_one(f"#{self.target_id}")
        except Exception:
            return None

    def on_mouse_down(self, event: events.MouseDown) -> None:
        if event.button != 1:
            return
        target = self._get_target_widget()
        if not target:
            return

        self._dragging = True
        self.capture_mouse()
        self.add_class("-dragging")
        target.add_class("-resizing")

        self._start_x = event.screen_x
        try:
            if target.styles.width and target.styles.width.value is not None:
                self._start_width = int(target.styles.width.value)
            elif target.region.width > 0:
                self._start_width = int(target.region.width)
            else:
                self._start_width = self.min_size
        except Exception:
            self._start_width = self.min_size
        self._current_width = self._start_width

        event.stop()

    def _clamp_for_screen(self, desired_width: int) -> int:
        try:
            screen_width = self.screen.size.width
        except Exception:
            return max(self.min_size, min(desired_width, self.max_size))
        return clamp_pane_width(
            desired_width,
            screen_width=screen_width,
            min_size=self.min_size,
            max_size=self.max_size,
            min_center_width=DEFAULT_MIN_CENTER_WIDTH,
            resizer_width=1,
        )

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if not self._dragging:
            return
        target = self._get_target_widget()
        if not target:
            return

        delta_x = event.screen_x - self._start_x
        if self.side == "left":
            new_width = self._start_width + delta_x
        else:  # right
            new_width = self._start_width - delta_x

        new_width = self._clamp_for_screen(new_width)
        if getattr(self, "_current_width", None) == new_width:
            event.stop()
            return

        self._current_width = new_width
        target.styles.width = new_width
        self.post_message(self.Resized(self.target_id, new_width))
        event.stop()

    def on_mouse_up(self, event: events.MouseUp) -> None:
        if not self._dragging:
            return
        self._dragging = False
        self.release_mouse()
        self.remove_class("-dragging")

        target = self._get_target_widget()
        if target:
            target.remove_class("-resizing")
            try:
                final_width = int(target.styles.width.value)
            except Exception:
                final_width = int(target.region.width) if target.region.width > 0 else self.min_size

            if self.setting_key:
                if hasattr(self.app, "save_settings"):
                    self.app.save_settings({self.setting_key: final_width})
                elif hasattr(self.app, "settings") and isinstance(self.app.settings, dict):
                    self.app.settings[self.setting_key] = final_width
            self.post_message(self.Resized(self.target_id, final_width))
        event.stop()

    def step(self, delta: int) -> int:
        """Step the target pane width by delta columns with automated fast-stepping animation decoupling."""
        target = self._get_target_widget()
        if not target or not target.display:
            return self.min_size

        try:
            current_w = (
                int(target.styles.width.value)
                if target.styles.width and target.styles.width.value is not None
                else int(target.region.width)
            )
        except Exception:
            current_w = self.min_size

        new_width = self._clamp_for_screen(current_w + delta)
        if new_width == current_w:
            return current_w

        target.add_class("-fast-stepping")
        target.styles.width = new_width

        if self.setting_key:
            if hasattr(self.app, "save_settings"):
                self.app.save_settings({self.setting_key: new_width})
            elif hasattr(self.app, "settings") and isinstance(self.app.settings, dict):
                self.app.settings[self.setting_key] = new_width

        self.post_message(self.Resized(self.target_id, new_width))

        def _cleanup():
            try:
                target.remove_class("-fast-stepping")
            except Exception:
                pass

        self.set_timer(0.2, _cleanup)
        return new_width
