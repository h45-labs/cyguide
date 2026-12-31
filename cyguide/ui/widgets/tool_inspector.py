"""Tool details and lesson availability in the Learn catalogue."""

import asyncio
from typing import Optional

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Label, Static

from cyguide.coordination.ether.discovery import Manifest, get_learning_recipes, is_installed
from cyguide.pedagogy.study import StudyCard
from cyguide.ui.widgets.panes import CataloguePreview


def _build_guidance_text(binary: str, bin_ready: bool, has_recipes: bool) -> str:
    """Return concise recovery/exploration guidance when a binary or recipe is absent."""
    if not bin_ready:
        study = "Study offline." if has_recipes else "No guided recipes. Read the overview offline."
        return f"{study} Check {binary} in Tool Health."
    if not has_recipes:
        return "No guided recipes. Open the tool to read its theory."
    return ""


def _format_recipe_marker(index: int, completed: bool) -> Text | str:
    """Return a green checkmark for completed recipes or a zero-padded index."""
    if completed:
        return Text("✓", style="#34d399")
    return f"{index:02d}"


def current_tool_recipes(manifest: Manifest, cards: tuple[StudyCard, ...] = ()) -> list:
    """Return the active recipe list shown in the inspector (manifest recipes take precedence)."""
    recipes = get_learning_recipes(manifest)
    return recipes if recipes else list(cards)


def completed_tool_recipes(app: object, tool_name: str) -> frozenset[str]:
    """Return completed recipe names for a tool from the in-memory dashboard service."""
    service = getattr(app, "dashboard_service", None)
    if service is None:
        return frozenset()
    completed = service.completed_recipes(tool_name)
    return frozenset(completed) if completed else frozenset()


def is_tool_complete(
    manifest: Manifest,
    cards: tuple[StudyCard, ...] = (),
    completed: frozenset[str] = frozenset(),
) -> bool:
    """Return True only when the tool has a nonempty current recipe set and all are complete."""
    recipes = current_tool_recipes(manifest, cards)
    return bool(recipes) and all(recipe.name in completed for recipe in recipes)


class RecipeRowItem(Horizontal):
    """A single numbered curriculum recipe row in the inspector pane."""

    def __init__(self, index: int, name: str, *, completed: bool = False):
        super().__init__(classes="inspector_recipe_row")
        self._num_label = Label(
            _format_recipe_marker(index, completed),
            classes="inspector_recipe_row_num",
            markup=False,
        )
        self._name_label = Label(name, classes="inspector_recipe_row_name", markup=False)

    def compose(self) -> ComposeResult:
        yield self._num_label
        yield self._name_label

    def update_recipe(self, index: int, name: str, *, completed: bool = False) -> None:
        self._num_label.update(_format_recipe_marker(index, completed))
        self._name_label.update(name)


class ToolInspectorPane(CataloguePreview):
    """Show the selected tool, its availability and any guided lessons."""

    def __init__(self, **kwargs):
        super().__init__(id="tool_inspector_pane", **kwargs)
        self.active_tool: Optional[str] = None
        self.active_manifest: Optional[Manifest] = None
        self._show_lock = asyncio.Lock()

    def compose(self) -> ComposeResult:
        with Horizontal(id="inspector_title_row"):
            yield Label("SELECT A TOOL", id="inspector_title", markup=False)
            yield Label("", id="meta_status_badge", markup=False)

        with VerticalScroll(id="inspector_desc_scroll", classes="preview_viewport"):
            yield Static("", id="inspector_desc_text", markup=False)
            yield Label("", id="inspector_guidance", markup=False)
            with Vertical(id="inspector_recipes_card"):
                yield Label("RECIPES", id="inspector_recipes_card_title", markup=False)
                yield Vertical(id="inspector_recipes_container")

        with Horizontal(id="inspector_action_bar"):
            yield Button(
                "Enter  Open tool",
                id="start_lesson_btn",
                classes="action-compact action-primary",
                variant="primary",
            )

    async def show_tool(
        self, name: str, manifest: Manifest, cards: tuple[StudyCard, ...] = ()
    ) -> None:
        """Render concise tool summary, availability, and numbered recipes."""
        async with self._show_lock:
            self.active_tool = name
            self.active_manifest = manifest

            bin_ready = is_installed(self.app.registry, name)
            status_text = "● Ready" if bin_ready else "○ Missing"
            status_cls = "status_ready" if bin_ready else "status_missing"

            self.query_one("#inspector_title", Label).update(manifest.meta.name)
            self._label("meta_status_badge", status_text).set_classes(status_cls)

            recipes = current_tool_recipes(manifest, cards)
            guidance = _build_guidance_text(
                manifest.meta.binary or manifest.meta.name, bin_ready, bool(recipes)
            )
            self._label("inspector_guidance", guidance).set_class(not bin_ready, "guidance_warning")

            summary = (
                getattr(manifest.meta, "one_line_summary", None)
                or getattr(manifest.meta, "description", None)
                or ""
            ).strip() or "No summary available for this tool."
            self.query_one("#inspector_desc_text", Static).update(summary)
            completed = self._completed_recipes(name)
            await self._render_recipes(recipes, completed=completed)
            self.query_one("#start_lesson_btn", Button).label = "Enter  Open tool"
            self.query_one("#inspector_action_bar").display = True
            self.query_one("#inspector_desc_scroll", VerticalScroll).scroll_home(animate=False)
            self.fit_content()

    def _label(self, identifier: str, text: str) -> Label:
        label = self.query_one(f"#{identifier}", Label)
        label.update(text)
        label.display = bool(text)
        return label

    def _completed_recipes(self, tool_name: str) -> frozenset[str]:
        return completed_tool_recipes(self.app, tool_name)

    async def _render_recipes(
        self, recipes: list, *, completed: frozenset[str] = frozenset()
    ) -> None:
        self.query_one("#inspector_recipes_card").display = bool(recipes)
        noun = "RECIPE" if len(recipes) == 1 else "RECIPES"
        done_count = sum(1 for recipe in recipes if recipe.name in completed)
        title = f"{len(recipes)} {noun}"
        if done_count:
            title = f"{title}  ·  {done_count} complete"
        self.query_one("#inspector_recipes_card_title", Label).update(title)
        container = self.query_one("#inspector_recipes_container", Vertical)
        rows = list(container.query(RecipeRowItem))
        additions = []
        for index, recipe in enumerate(recipes, start=1):
            is_done = recipe.name in completed
            if index - 1 < len(rows):
                rows[index - 1].update_recipe(index, recipe.name, completed=is_done)
            else:
                additions.append(RecipeRowItem(index, recipe.name, completed=is_done))
        for row in rows[len(recipes) :]:
            await row.remove()
        if additions:
            await container.mount(*additions)

    async def show_empty(self, message: str) -> None:
        """Remove every trace of the previous selection, including its action."""
        async with self._show_lock:
            self.active_tool = self.active_manifest = None
            self.query_one("#inspector_title", Label).update("No tools found")
            self._label("meta_status_badge", "")
            self._label("inspector_guidance", "")
            self.query_one("#inspector_desc_text", Static).update(message)
            self.query_one("#inspector_action_bar").display = False
            await self._render_recipes([])
            self.query_one("#inspector_desc_scroll", VerticalScroll).scroll_home(animate=False)
            self.fit_content()
