"""Shared single-line headers, metadata rows and empty states."""

from rich.text import Text
from textual.containers import Horizontal, Vertical
from textual.widgets import Input, Label, ListItem, Static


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
