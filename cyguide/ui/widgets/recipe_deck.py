"""Learning Mode recipe navigation and reading view."""

from __future__ import annotations

from typing import Any, Optional

from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.widgets import Button, Label, ListItem, ListView, Static

from cyguide.pedagogy.learning import ToolLearningContext
from cyguide.pedagogy.study import StudyCard


class RecipeActionButton(Button):
    """Button inside recipe cards that does not capture focus to prevent TabPane focus snapping."""

    can_focus = False


class RecipeList(ListView):
    """Keep the keyboard cursor in view as configuration space changes."""

    class ToggleComplete(Message):
        """Posted when the user presses M on a focused recipe item."""

        def __init__(
            self,
            recipe_list: RecipeList,
            item: RecipeListItem,
            index: int,
        ) -> None:
            super().__init__()
            self.recipe_list = recipe_list
            self.item = item
            self.index = index

        @property
        def control(self) -> RecipeList:
            return self.recipe_list

    def on_resize(self) -> None:
        item = self.highlighted_child
        if item is not None:
            self.call_after_refresh(self.scroll_to_widget, item, animate=False)

    def on_key(self, event: events.Key) -> None:
        if event.key in ("m", "M") and self.has_focus and self.display:
            event.stop()
            event.prevent_default()
            item = self.highlighted_child
            if isinstance(item, RecipeListItem) and self.index is not None:
                self.post_message(self.ToggleComplete(self, item, self.index))


class RecipeListItem(ListItem):
    """List item for workflow recipes in sidebar."""

    def __init__(self, recipe: Any, tool_name: str, completed: bool = False):
        super().__init__()
        self.recipe = recipe
        self.tool_name = tool_name
        self.completed = completed

    def _format_label(self) -> str:
        name = getattr(self.recipe, "title", None) or getattr(self.recipe, "name", "Recipe")
        prefix = "✓" if self.completed else "▸"
        return f"{prefix} {name}"

    def set_completed(self, completed: bool) -> None:
        """Update completion state and refresh the sidebar label in place."""
        self.completed = completed
        self.query_one(".recipe_name", Label).update(self._format_label())

    def compose(self) -> ComposeResult:
        yield Label(self._format_label(), classes="recipe_name", markup=False)


class RecipeDeck(VerticalScroll):
    """Deep widget presenting structured workflow recipes and tool reference cards."""

    def __init__(self, **kwargs: Any):
        super().__init__(**kwargs)
        self.current_context: Optional[ToolLearningContext] = None

    def on_resize(self) -> None:
        """Keep the selected reading visible when the paragraphs reflow."""
        selected = next(iter(self.query(".study_card.selected")), None)
        if selected is not None and selected.id not in ("study_card_0", "course_lesson_card"):
            self.call_after_refresh(self.scroll_to_widget, selected, animate=False)

    async def load_tool_context(
        self,
        context: ToolLearningContext,
        cards: tuple[StudyCard, ...] = (),
        completed_names: frozenset[str] = frozenset(),
    ) -> None:
        """Clear and mount tool metadata card and workflow recipe cards."""
        self.current_context = context
        await self.remove_children()

        heading = context.tool_name
        if not context.is_installed:
            heading += "  ·  Not installed"
        await self.mount(Static(heading, classes="recipes_header_intro", markup=False))
        if cards:
            await self.mount(
                Static("Read-only  ·  ↑↓ Browse  ·  M Done", classes="recipe_hint"),
                *(
                    Vertical(
                        Label(
                            self._format_card_title(index, card.name, card.name in completed_names),
                            classes="recipe_card_title",
                            markup=False,
                        ),
                        Label(card.description, classes="recipe_card_desc", markup=False),
                        classes="recipe_card study_card" + (" selected" if index == 0 else ""),
                        id=f"study_card_{index}",
                    )
                    for index, card in enumerate(cards)
                ),
            )
        elif context.recipes:
            await self.mount(
                Static("Workflow recipes  ·  M Done", classes="recipe_hint"),
                *(
                    self._workflow_card(
                        index,
                        recipe,
                        completed=getattr(recipe, "name", "") in completed_names,
                    )
                    for index, recipe in enumerate(context.recipes)
                ),
            )
        else:
            await self.mount(
                Static(
                    context.description or context.summary, classes="recipe_card_desc", markup=False
                ),
                Static(
                    "No recipes yet. Press Ctrl+Left to read Theory offline, "
                    "or Esc to choose another tool.",
                    id="recipes_empty_state",
                    markup=False,
                ),
            )
        self.scroll_home(animate=False)

    async def load_course_lesson(
        self,
        provider_name: str,
        course_title: str,
        index: int,
        total: int,
        lesson: Any,
        *,
        completed: bool = False,
    ) -> None:
        """Render a single course lesson inside the shared reading deck."""
        self.current_context = None
        await self.remove_children()
        fields: list[Any] = [
            Label(
                self._format_card_title(index, lesson.title, completed),
                classes="recipe_card_title",
                markup=False,
            ),
            Static(lesson.body, classes="recipe_card_desc", markup=False),
        ]
        if getattr(lesson, "tools", ()):
            fields.append(
                Label(
                    f"Optional tools: {', '.join(lesson.tools)}",
                    classes="recipe_card_flags_badge",
                    markup=False,
                )
            )
        await self.mount(
            Static(
                f"{provider_name}  ·  {course_title}", classes="recipes_header_intro", markup=False
            ),
            Static(
                f"Lesson {index + 1} of {total}  ·  ↑↓ Lessons  ·  Enter Open  ·  M Done",
                classes="recipe_hint",
                markup=False,
            ),
            Vertical(
                *fields,
                classes="recipe_card study_card selected",
                id="course_lesson_card",
            ),
        )
        self.scroll_home(animate=False)

    @staticmethod
    def _format_card_title(index: int, name: str, completed: bool = False) -> str:
        prefix = "✓ " if completed else ""
        return f"{prefix}{index + 1:02}  {name}"

    def set_recipe_completed(
        self,
        index: int,
        name: str,
        completed: bool,
        is_study: bool = False,
        card_id: str | None = None,
    ) -> None:
        """Update a single recipe, study card, or course lesson heading in place."""
        target_id = card_id or (f"#study_card_{index}" if is_study else f"#recipe_card_{index}")
        title = self.query_one(f"{target_id} .recipe_card_title", Label)
        title.update(self._format_card_title(index, name, completed))

    @classmethod
    def _workflow_card(cls, index: int, recipe: Any, completed: bool = False) -> Vertical:
        name = getattr(recipe, "name", "Recipe")
        fields = [
            Label(
                cls._format_card_title(index, name, completed),
                classes="recipe_card_title",
                markup=False,
            ),
            Label(
                getattr(recipe, "description", "") or "No description provided.",
                classes="recipe_card_desc",
                markup=False,
            ),
        ]
        if flags := getattr(recipe, "flags", None):
            fields.append(Label(" ".join(flags), classes="recipe_card_flags_badge", markup=False))
        return Vertical(
            *fields,
            Horizontal(
                RecipeActionButton(
                    "ASK AI",
                    id=f"ask_recipe_{index}",
                    classes="action-compact recipe_card_btn recipe_ask_btn",
                ),
                RecipeActionButton(
                    "▶ RUN",
                    id=f"load_recipe_{index}",
                    classes="action-compact recipe_card_btn recipe_run_btn",
                ),
                classes="recipe_card_actions",
            ),
            classes="recipe_card",
            id=f"recipe_card_{index}",
        )

    def set_active_recipe_state(self, active_recipe_idx: Optional[int], is_running: bool) -> None:
        """Update recipe card button labels and disabled states."""
        try:
            for btn in self.query(".recipe_run_btn, .recipe_stop_btn"):
                if btn.id and btn.id.startswith("load_recipe_"):
                    idx_str = btn.id.replace("load_recipe_", "")
                    if idx_str.isdigit():
                        btn_idx = int(idx_str)
                        if is_running:
                            if active_recipe_idx is not None and btn_idx == active_recipe_idx:
                                btn.label = "■ STOP"
                                btn.remove_class("recipe_run_btn")
                                btn.add_class("recipe_stop_btn")
                                btn.disabled = False
                            else:
                                btn.disabled = True
                        else:
                            btn.label = "▶ RUN"
                            btn.remove_class("recipe_stop_btn")
                            btn.add_class("recipe_run_btn")
                            btn.disabled = False

            for ask_btn in self.query(".recipe_ask_btn"):
                ask_btn.disabled = is_running
        except Exception:
            pass

    def reset_buttons(self) -> None:
        """Restore all buttons to idle state."""
        self.set_active_recipe_state(active_recipe_idx=None, is_running=False)
