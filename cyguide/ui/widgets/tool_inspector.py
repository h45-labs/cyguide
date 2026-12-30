"""Tool details and lesson availability in the Learn catalogue."""

import asyncio
from functools import lru_cache
from typing import Optional

from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Label, Static

from cyguide.coordination.ether.discovery import Manifest, get_learning_recipes, is_installed
from cyguide.ui.widgets.markdown import CyGuideMarkdown, render_markdown


@lru_cache(maxsize=128)
def _get_tool_theory_markdown(desc: str, theory: str) -> CyGuideMarkdown:
    """Cache the displayed content so a registry reload can replace a lesson."""
    if theory:
        full_md = f"**{desc}**\n\n{theory}" if desc else theory
    else:
        full_md = desc or "No theoretical overview available for this tool."

    return render_markdown(full_md, code_theme="monokai")


def _build_guidance_text(binary: str, bin_ready: bool, has_recipes: bool) -> str:
    """Return concise recovery/exploration guidance when a binary or recipe is absent."""
    if not bin_ready:
        study = "Study offline." if has_recipes else "No guided recipes. Read the overview offline."
        return f"{study} Check {binary} in Tool Health."
    if not has_recipes:
        return "No guided recipes. Open the tool to read its theory."
    return ""


class RecipeRowItem(Horizontal):
    """A single curriculum recipe row in the inspector pane."""

    def __init__(self, name: str, flags_display: str):
        super().__init__(classes="inspector_recipe_row")
        self._name_label = Label(f"• {name}", classes="inspector_recipe_row_name", markup=False)
        self._flags_label = Label(flags_display, classes="inspector_recipe_row_flags", markup=False)

    def compose(self) -> ComposeResult:
        yield self._name_label
        yield self._flags_label

    def update_recipe(self, name: str, flags_display: str) -> None:
        self._name_label.update(f"• {name}")
        self._flags_label.update(flags_display)


class ToolInspectorPane(Vertical):
    """Show the selected tool, its availability and any guided lessons."""

    WIDE_BREAKPOINT = 72

    def __init__(self, **kwargs):
        super().__init__(id="tool_inspector_pane", **kwargs)
        self.active_tool: Optional[str] = None
        self.active_manifest: Optional[Manifest] = None
        self._show_lock = asyncio.Lock()

    def on_resize(self, event: events.Resize) -> None:
        self.set_class(event.size.width >= self.WIDE_BREAKPOINT, "wide")

    def compose(self) -> ComposeResult:
        with Vertical(id="inspector_header_card"):
            with Horizontal(id="inspector_title_row"):
                yield Label("SELECT A TOOL", id="inspector_title", markup=False)
                yield Label("", id="inspector_category_badge", markup=False)
            with Horizontal(id="inspector_meta_bar"):
                yield Label("", id="meta_status_badge", markup=False)
                yield Label("", id="meta_binary_badge", markup=False)

        with Horizontal(id="inspector_split_body"):
            with Vertical(id="inspector_desc_card", classes="inspector_card"):
                yield Label("OVERVIEW", id="overview_title", classes="inspector_card_title")
                with VerticalScroll(id="inspector_desc_scroll"):
                    yield Label("", id="meta_produces_badge", markup=False)
                    yield Label("", id="inspector_guidance", markup=False)
                    yield Static("", id="inspector_desc_text", markup=False)

            with Vertical(id="inspector_recipes_card", classes="inspector_card"):
                yield Label(
                    "RECIPES",
                    id="inspector_recipes_card_title",
                    classes="inspector_card_title",
                    markup=False,
                )
                with VerticalScroll(id="inspector_recipes_scroll"):
                    yield Vertical(id="inspector_recipes_container")

        with Horizontal(id="inspector_action_bar"):
            yield Button(
                "▸ Open tool",
                id="start_lesson_btn",
                classes="action-compact action-primary",
                variant="primary",
            )

    async def show_tool(self, name: str, manifest: Manifest) -> None:
        """Render security tool briefing and curriculum recipe outline."""
        async with self._show_lock:
            self.active_tool = name
            self.active_manifest = manifest

            bin_ready = is_installed(self.app.registry, name)
            status_text = "● Ready" if bin_ready else "○ Not in PATH"
            status_cls = "status_ready" if bin_ready else "status_missing"

            self.query_one("#inspector_title", Label).update(manifest.meta.name)
            self.query_one("#inspector_category_badge", Label).update(
                manifest.meta.category.upper()
            )
            self.query_one("#inspector_meta_bar").display = True
            self._label("meta_status_badge", status_text).set_classes(status_cls)
            self._label("meta_binary_badge", f"CLI: {manifest.meta.binary}")
            output = manifest.output or {}
            types = output.get("produces") or output.get("emits") or []
            self._label("meta_produces_badge", "Produces: " + ", ".join(types) if types else "")

            recipes = get_learning_recipes(manifest)
            guidance = _build_guidance_text(
                manifest.meta.binary or manifest.meta.name, bin_ready, bool(recipes)
            )
            self._label("inspector_guidance", guidance).set_class(not bin_ready, "guidance_warning")
            self.query_one("#overview_title", Label).update("OVERVIEW")
            overview = _get_tool_theory_markdown(
                (manifest.meta.description or manifest.meta.one_line_summary or "").strip(),
                (manifest.meta.theory or "").strip(),
            )
            self.query_one("#inspector_desc_text", Static).update(overview)
            self.query_one("#inspector_desc_scroll", VerticalScroll).scroll_home(animate=False)
            await self._render_recipes(recipes)
            self.query_one("#start_lesson_btn", Button).label = (
                "▸ Start guided lesson" if recipes else "▸ Open tool"
            )
            self.query_one("#inspector_action_bar").display = True

    def _label(self, identifier: str, text: str) -> Label:
        label = self.query_one(f"#{identifier}", Label)
        label.update(text)
        label.display = bool(text)
        return label

    async def _render_recipes(self, recipes: list) -> None:
        self.query_one("#inspector_recipes_card").display = bool(recipes)
        self.query_one("#inspector_recipes_card_title", Label).update(f"RECIPES ({len(recipes)})")
        container = self.query_one("#inspector_recipes_container", Vertical)
        rows = list(container.query(RecipeRowItem))
        additions = []
        for index, recipe in enumerate(recipes):
            flags = " ".join(getattr(recipe, "flags", None) or []) or "(standard)"
            if index < len(rows):
                rows[index].update_recipe(recipe.name, flags)
            else:
                additions.append(RecipeRowItem(recipe.name, flags))
        for row in rows[len(recipes) :]:
            await row.remove()
        if additions:
            await container.mount(*additions)
        self.query_one("#inspector_recipes_scroll", VerticalScroll).scroll_home(animate=False)

    async def show_empty(self, message: str) -> None:
        """Remove every trace of the previous selection, including its action."""
        async with self._show_lock:
            self.active_tool = self.active_manifest = None
            self.query_one("#inspector_title", Label).update("No tools found")
            self.query_one("#inspector_category_badge", Label).update("")
            self.query_one("#inspector_meta_bar").display = False
            for name in (
                "meta_status_badge",
                "meta_binary_badge",
                "meta_produces_badge",
                "inspector_guidance",
            ):
                self._label(name, "")
            self.query_one("#overview_title", Label).update("NEXT STEP")
            self.query_one("#inspector_desc_text", Static).update(message)
            self.query_one("#inspector_desc_scroll", VerticalScroll).scroll_home(animate=False)
            self.query_one("#inspector_action_bar").display = False
            await self._render_recipes([])
