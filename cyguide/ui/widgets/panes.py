"""Shared single-line headers, metadata rows, empty states, and responsive pane layout."""

from dataclasses import dataclass
from typing import Callable, Sequence

from rich.text import Text
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import Input, Label, ListItem, Static

from cyguide.ui.widgets.resizer import (
    DEFAULT_MIN_CENTER_WIDTH,
    PaneSpec,
    TwoPaneLayoutDecision,
    resolve_two_pane_layout,
)


class ScreenHeader(Horizontal):
    """Top-level screen header bar with left-rail focus grammar."""

    def __init__(self, *children, id: str | None = None, classes: str = "") -> None:
        combined = f"screen-header {classes}".strip()
        super().__init__(*children, id=id, classes=combined)


class SidebarBrand(Static):
    """Top-of-sidebar brand signature aligned to the screen header height."""

    def __init__(
        self,
        content: Text | str = "",
        *,
        id: str | None = None,
        classes: str = "",
        markup: bool = False,
    ) -> None:
        combined = f"sidebar-brand {classes}".strip()
        super().__init__(content, id=id, classes=combined, markup=markup)


class SearchWell(Horizontal):
    """Single-line search input well with label, input, and optional hint."""

    def __init__(
        self,
        *,
        label: str = "SEARCH",
        placeholder: str = "",
        hint: str = "",
        input_id: str = "search_input",
        id: str | None = None,
        classes: str = "",
    ) -> None:
        children = [
            Label(label, id="search_label", classes="search-well-label", markup=False),
            Input(
                placeholder=placeholder,
                id=input_id,
                classes="search-well-input",
                select_on_focus=False,
            ),
        ]
        if hint:
            children.append(Label(hint, id="search_hint", classes="search-well-hint", markup=False))
        combined = f"search-well {classes}".strip()
        super().__init__(*children, id=id, classes=combined)


class PaneHeader(Horizontal):
    """Keep the heading and optional filter badge on the same line."""

    def __init__(
        self,
        title: Text | str,
        *,
        title_id: str | None = None,
        badge: str = "",
        badge_id: str | None = None,
        id: str | None = None,
    ):
        children = [Label(title, id=title_id, classes="pane_title", markup=False)]
        if badge or badge_id:
            children.append(Label(badge, id=badge_id, classes="pane_filter_badge", markup=False))
        super().__init__(*children, id=id, classes="pane_header")


class DashboardRow(ListItem):
    """Truncate the name before the metadata. Preserve both children on refresh."""

    def __init__(
        self,
        primary: Text | str,
        meta: Text | str = "",
        *,
        markup: bool = False,
        id: str | None = None,
    ):
        self.name_label = Static(primary, markup=markup)
        self.metadata_label = Static(meta, classes="dashboard_meta", markup=markup)
        self.metadata_label.display = bool(meta)
        super().__init__(self.name_label, self.metadata_label, classes="dashboard_row", id=id)

    def update_content(self, primary: Text | str, meta: Text | str = "") -> None:
        self.name_label.update(primary)
        self.metadata_label.update(meta)
        self.metadata_label.display = bool(meta)


class PaneStatusItem(ListItem):
    """Give inline feedback without adding a selectable row."""

    def __init__(self, message: Text | str, *, markup: bool = False, id: str | None = None):
        super().__init__(Static(message, markup=markup), id=id, disabled=True)


class PaneEmptyState(Vertical):
    """Pair an empty-state heading with a recovery hint."""

    def __init__(
        self,
        title: str,
        hint: str,
        *,
        title_classes: str = "session_empty_title",
        hint_classes: str = "session_empty_hint",
        classes: str = "session_empty_card",
        id: str | None = None,
    ):
        super().__init__(
            Label(title, classes=title_classes, markup=False),
            Label(hint, classes=hint_classes, markup=False),
            id=id,
            classes=classes,
        )


class CataloguePreview(Vertical):
    """Let short lists hug their action and reserve the final two rows on overflow."""

    def on_resize(self) -> None:
        self.fit_content()

    def fit_content(self) -> None:
        self.call_after_refresh(self._fit_viewport)

    def _fit_viewport(self) -> None:
        viewport = self.query_one(".preview_viewport")
        if self.content_region.height and viewport.display:
            viewport.styles.max_height = max(1, self.content_region.bottom - viewport.region.y - 2)


@dataclass(frozen=True)
class ResponsivePaneSlot:
    """Configuration for one collapsible side pane managed by responsive layout."""

    pane_id: str
    handle_id: str
    hidden_class: str
    spec: PaneSpec
    on_visible: Callable[[int], None] | None = None


@dataclass(frozen=True)
class ResponsiveLayoutResult:
    """Outcome of applying a two-pane responsive layout pass."""

    width: int
    height: int
    too_small: bool
    decision: TwoPaneLayoutDecision | None
    focused_id: str | None


def can_reach_widget(widget: Widget | None) -> bool:
    """Return True when a mounted, focusable widget and all its ancestors are visible."""
    if widget is None or not widget.is_mounted or not widget.focusable:
        return False
    return all(
        node.display
        and not node.has_class("hidden")
        and not node.has_class("collapsed")
        and not node.has_class("hidden_sidebar")
        for node in widget.ancestors_with_self
    )


def ensure_visible_focus(
    screen: Screen | Widget,
    *,
    container_selector: str,
    fallback_selectors: Sequence[str],
    last_focus_id: str | None = None,
) -> str | None:
    """Preserve reachable focus across resizes; recover when focus is lost or hidden."""
    if not screen.is_mounted:
        return last_focus_id
    focused = getattr(screen, "focused", None)
    if can_reach_widget(focused):
        return focused.id if focused and focused.id else last_focus_id

    try:
        container = screen.query_one(container_selector)
    except Exception:
        return last_focus_id

    if not container.display or container.has_class("hidden"):
        if hasattr(screen, "set_focus"):
            screen.set_focus(None)
        return last_focus_id

    candidates: list[str] = []
    if last_focus_id:
        candidates.append(f"#{last_focus_id}")
    candidates.extend(fallback_selectors)

    for selector in candidates:
        try:
            candidate = screen.query_one(selector)
        except Exception:
            continue
        if can_reach_widget(candidate):
            candidate.focus()
            return candidate.id or last_focus_id
    return last_focus_id


def resolve_screen_dimensions(
    screen: Screen | Widget,
    screen_width: int | None = None,
    screen_height: int | None = None,
) -> tuple[int, int] | None:
    """Resolve positive (width, height) from explicit args, screen size, or app size."""
    try:
        width = (
            int(screen_width)
            if screen_width is not None
            else (screen.size.width or screen.app.size.width)
        )
        height = (
            int(screen_height)
            if screen_height is not None
            else (screen.size.height or screen.app.size.height)
        )
    except Exception:
        return None
    if width <= 0 or height <= 0:
        return None
    return width, height


def apply_two_pane_responsive_layout(
    screen: Screen | Widget,
    *,
    screen_width: int | None = None,
    screen_height: int | None = None,
    min_screen_width: int,
    min_screen_height: int,
    container_selector: str,
    warning_selector: str,
    primary: ResponsivePaneSlot,
    secondary: ResponsivePaneSlot,
    min_center_width: int = DEFAULT_MIN_CENTER_WIDTH,
    priority: str = "primary",
    fallback_focus_selectors: Sequence[str] = (),
    last_focus_id: str | None = None,
    on_layout_applied: Callable[[int, TwoPaneLayoutDecision], None] | None = None,
) -> ResponsiveLayoutResult | None:
    """Apply shared two-pane responsive layout and recover reachable keyboard focus."""
    dims = resolve_screen_dimensions(screen, screen_width, screen_height)
    if dims is None:
        return None
    width, height = dims

    too_small = width < min_screen_width or height < min_screen_height
    try:
        container = screen.query_one(container_selector)
        warning = screen.query_one(warning_selector)
    except Exception:
        return None

    container.set_class(too_small, "hidden")
    container.display = not too_small
    warning.set_class(not too_small, "hidden")
    warning.display = too_small

    if too_small:
        focused_id = ensure_visible_focus(
            screen,
            container_selector=container_selector,
            fallback_selectors=fallback_focus_selectors,
            last_focus_id=last_focus_id,
        )
        return ResponsiveLayoutResult(
            width=width,
            height=height,
            too_small=True,
            decision=None,
            focused_id=focused_id,
        )

    decision = resolve_two_pane_layout(
        width,
        primary=primary.spec,
        secondary=secondary.spec,
        min_center_width=min_center_width,
        priority=priority,
    )

    for slot, layout in ((primary, decision.primary), (secondary, decision.secondary)):
        try:
            pane = screen.query_one(f"#{slot.pane_id}")
            handle = screen.query_one(f"#{slot.handle_id}")
        except Exception:
            continue
        pane.set_class(not layout.visible, slot.hidden_class)
        pane.display = layout.visible
        handle.set_class(not layout.visible, "hidden")
        handle.display = layout.visible
        if layout.visible:
            pane.styles.width = layout.width
            if slot.on_visible is not None:
                slot.on_visible(layout.width)

    if on_layout_applied is not None:
        on_layout_applied(width, decision)

    focused_id = ensure_visible_focus(
        screen,
        container_selector=container_selector,
        fallback_selectors=fallback_focus_selectors,
        last_focus_id=last_focus_id,
    )
    return ResponsiveLayoutResult(
        width=width,
        height=height,
        too_small=False,
        decision=decision,
        focused_id=focused_id,
    )
