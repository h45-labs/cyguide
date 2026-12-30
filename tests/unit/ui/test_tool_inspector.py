"""Unit tests for the extracted ToolInspectorPane widget."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Label

from cyguide.ui.widgets.tool_inspector import ToolInspectorPane

pytestmark = [pytest.mark.fast, pytest.mark.asyncio]


def _make_manifest(
    name: str = "nmap",
    *,
    category: str = "Network Reconnaissance",
    binary: str = "nmap",
    description: str = "Network mapper",
    theory: str = "TCP/IP discovery fundamentals.",
    produces: list[str] | None = None,
    recipes: list[tuple[str, list[str]]] | None = None,
) -> SimpleNamespace:
    meta = SimpleNamespace(
        name=name,
        binary=binary,
        category=category,
        description=description,
        one_line_summary=description,
        theory=theory,
    )
    learning = SimpleNamespace(
        flags=[],
        recipes=[
            SimpleNamespace(name=r_name, description="Example", flags=r_flags)
            for r_name, r_flags in (recipes or [])
        ],
    )
    return SimpleNamespace(
        meta=meta,
        input={},
        output={"produces": produces} if produces is not None else {},
        learning=learning,
    )


class _InspectorHostApp(App[None]):
    CSS_PATH = Path(__file__).resolve().parents[3] / "cyguide/ui/style.css"

    def __init__(self, installed_tools: set[str] | None = None):
        super().__init__()
        installed = installed_tools or set()
        self.registry = SimpleNamespace(
            get_tool_summary=lambda name, include_profiles=False: {
                "binary": name,
                "installed": name in installed,
            }
        )

    def compose(self) -> ComposeResult:
        yield ToolInspectorPane()


async def test_inspector_responsive_layout_and_no_nested_borders():
    """Narrow (80x24 workspace ~48x17) stacks cleanly; wide (132x42 ~93x35) splits horizontally."""
    app = _InspectorHostApp(installed_tools={"nmap"})
    manifest = _make_manifest(
        "nmap",
        produces=["network.host", "network.service"],
        recipes=[("Quick Scan", ["-sV"]), ("Ping Sweep", ["-sn"])],
    )

    async with app.run_test(size=(48, 17)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        await pane.show_tool("nmap", manifest)
        await pilot.pause()

        assert not pane.has_class("wide")
        desc_card = pane.query_one("#inspector_desc_card")
        recipes_card = pane.query_one("#inspector_recipes_card")
        assert desc_card.region.y < recipes_card.region.y
        assert desc_card.region.width == recipes_card.region.width

        # No nested 4-sided box borders inside the outer pane border.
        assert desc_card.styles.border_top[0] in ("", "none")
        assert desc_card.styles.border_bottom[0] in ("", "none")
        assert recipes_card.styles.border_bottom[0] in ("", "none")
        assert recipes_card.styles.border_right[0] in ("", "none")

        # The shared rounded action stays fully visible inside the 17-row budget.
        btn = pane.query_one("#start_lesson_btn", Button)
        assert btn.region.height == 3
        assert btn.region.bottom <= pane.region.bottom

        # Resize to wide workspace (~93x35) -> side-by-side split with independent scrolls.
        await pilot.resize_terminal(93, 35)
        await pilot.pause()

        assert pane.has_class("wide")
        split_body = pane.query_one("#inspector_split_body", Horizontal)
        assert split_body is not None
        assert desc_card.region.x < recipes_card.region.x
        assert desc_card.region.y == recipes_card.region.y
        assert pane.query_one("#inspector_desc_scroll", VerticalScroll).region.height > 0
        assert pane.query_one("#inspector_recipes_scroll", VerticalScroll).region.height > 0

        # Resize back to narrow -> stacks again.
        await pilot.resize_terminal(48, 17)
        await pilot.pause()
        assert not pane.has_class("wide")
        assert desc_card.region.y < recipes_card.region.y


async def test_inspector_long_output_types_and_literal_content():
    """Long output type lists remain completely readable and bracketed text renders literally."""
    app = _InspectorHostApp(installed_tools={"nuclei"})
    produces = [
        "network.host",
        "network.service",
        "web.endpoint",
        "web.technology",
        "vulnerability.found",
    ]
    manifest = _make_manifest(
        "nuclei",
        category="Vulnerability [Assessment]",
        produces=produces,
        recipes=[("Scan [TCP]", ["-u", "[target]"])],
    )

    async with app.run_test(size=(48, 17)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        await pane.show_tool("nuclei", manifest)
        await pilot.pause()

        produces_badge = pane.query_one("#meta_produces_badge", Label)
        rendered = str(produces_badge.render())
        for item in produces:
            assert item in rendered
        assert produces_badge.region.right <= pane.region.right
        assert produces_badge.region.height >= 2

        cat_badge = pane.query_one("#inspector_category_badge", Label)
        assert "[ASSESSMENT]" in str(cat_badge.render())

        recipe_name = pane.query_one(".inspector_recipe_row_name", Label)
        recipe_flags = pane.query_one(".inspector_recipe_row_flags", Label)
        assert "[TCP]" in str(recipe_name.render())
        assert "[target]" in str(recipe_flags.render())


async def test_inspector_explains_missing_binary_and_no_recipes_while_allowing_learning():
    """Missing binary and no-recipe tools explain recovery and keep offline learning enabled."""
    app = _InspectorHostApp(installed_tools={"ready_tool", "ready_no_recipes"})
    ready_with_recipes = _make_manifest("ready_tool", recipes=[("Scan", ["-sV"])])
    missing_with_recipes = _make_manifest(
        "missing_tool", binary="missing-bin", recipes=[("Scan", ["-sV"])]
    )
    del missing_with_recipes.learning.recipes[0].flags
    ready_no_recipes = _make_manifest("ready_no_recipes", binary="ready-bin", recipes=[])
    missing_no_recipes = _make_manifest("missing_no_recipes", binary="absent-bin", recipes=[])

    async with app.run_test(size=(48, 17)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        guidance = pane.query_one("#inspector_guidance", Label)
        btn = pane.query_one("#start_lesson_btn", Button)
        recipes_card = pane.query_one("#inspector_recipes_card")

        # 1. Installed + recipes: no guidance banner needed, button enabled.
        await pane.show_tool("ready_tool", ready_with_recipes)
        await pilot.pause()
        assert not guidance.display
        assert recipes_card.display
        assert not btn.disabled
        assert "Start guided lesson" in str(btn.label)

        # 2. Missing binary + recipes: explains missing binary + Tool Health, offline learning works.
        await pane.show_tool("missing_tool", missing_with_recipes)
        assert "(standard)" in str(pane.query_one(".inspector_recipe_row_flags", Label).render())
        await pilot.pause()
        assert guidance.display
        text = str(guidance.render())
        assert "missing-bin" in text
        assert "Tool Health" in text
        assert "offline" in text.lower()
        assert recipes_card.display
        assert not btn.disabled

        # 3. Installed + no recipes: hides recipes card (compat), explains what learner can do.
        await pane.show_tool("ready_no_recipes", ready_no_recipes)
        await pilot.pause()
        assert not recipes_card.display
        assert guidance.display
        text = str(guidance.render())
        assert "no guided recipes" in text.lower()
        assert not btn.disabled
        assert "Open tool" in str(btn.label)

        # 4. Missing binary + no recipes: explains both and keeps Open tool enabled.
        await pane.show_tool("missing_no_recipes", missing_no_recipes)
        await pilot.pause()
        assert not recipes_card.display
        assert guidance.display
        text = str(guidance.render())
        assert "absent-bin" in text
        assert "Tool Health" in text
        assert "no guided recipes" in text.lower()
        assert not btn.disabled
        assert "Open tool" in str(btn.label)


async def test_inspector_keyboard_reachability_and_scrolling():
    """Description, recipes, and action button are reachable by Tab and scrollable by keyboard."""
    app = _InspectorHostApp(installed_tools={"nmap"})
    long_theory = "\n\n".join(f"Paragraph {i}: detailed protocol theory." for i in range(1, 20))
    many_recipes = [(f"Recipe {i}", [f"-flag{i}"]) for i in range(1, 20)]
    manifest = _make_manifest("nmap", theory=long_theory, recipes=many_recipes)

    async with app.run_test(size=(48, 17)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        await pane.show_tool("nmap", manifest)
        await pilot.pause()

        desc_scroll = pane.query_one("#inspector_desc_scroll", VerticalScroll)
        recipes_scroll = pane.query_one("#inspector_recipes_scroll", VerticalScroll)
        btn = pane.query_one("#start_lesson_btn", Button)

        desc_scroll.focus()
        await pilot.pause()
        assert app.focused is desc_scroll
        await pilot.press("pagedown")
        await pilot.pause()
        assert desc_scroll.scroll_y > 0

        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is recipes_scroll
        await pilot.press("pagedown")
        await pilot.pause()
        assert recipes_scroll.scroll_y > 0

        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is btn

        # Without recipes, Tab skips hidden recipes scroll straight to the action button.
        no_recipe_manifest = _make_manifest("whois", theory=long_theory, recipes=[])
        await pane.show_tool("whois", no_recipe_manifest)
        await pilot.pause()
        desc_scroll.focus()
        await pilot.pause()
        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is btn


async def test_inspector_clears_stale_data_on_switch_and_empty():
    """Switching tools or entering empty state clears stale badges, recipes, and scroll offsets."""
    app = _InspectorHostApp(installed_tools={"nmap"})
    tool_a = _make_manifest(
        "nmap",
        category="Network Reconnaissance",
        produces=["network.host", "network.service"],
        theory="\n\n".join(f"Line {i}" for i in range(30)),
        recipes=[(f"Recipe {i}", [f"-f{i}"]) for i in range(10)],
    )
    tool_b = _make_manifest(
        "gobuster",
        category="Web Enumeration",
        produces=[],
        theory="Directory brute forcer.",
        recipes=[],
    )

    async with app.run_test(size=(48, 17)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        await pane.show_tool("nmap", tool_a)
        await pilot.pause()

        desc_scroll = pane.query_one("#inspector_desc_scroll", VerticalScroll)
        desc_scroll.focus()
        await pilot.press("pagedown")
        await pilot.pause()
        assert desc_scroll.scroll_y > 0

        # Switch to tool_b (no produces, no recipes)
        await pane.show_tool("gobuster", tool_b)
        await pilot.pause()
        assert pane.active_tool == "gobuster"
        produces_badge = pane.query_one("#meta_produces_badge", Label)
        assert not produces_badge.display
        assert str(produces_badge.render()) == ""
        assert len(pane.query(".inspector_recipe_row")) == 0
        assert desc_scroll.scroll_y == 0

        # Show tool_a again, then call show_empty
        await pane.show_tool("nmap", tool_a)
        await pilot.pause()
        assert len(pane.query(".inspector_recipe_row")) == 10

        await pane.show_empty("No matching tools")
        await pilot.pause()
        assert pane.active_tool is None
        assert pane.active_manifest is None
        assert not pane.query_one("#meta_status_badge").display
        assert not pane.query_one("#meta_binary_badge").display
        assert not pane.query_one("#meta_produces_badge").display
        assert not pane.query_one("#inspector_guidance").display
        assert not pane.query_one("#inspector_recipes_card").display
        assert not pane.query_one("#inspector_action_bar").display
        assert len(pane.query(".inspector_recipe_row")) == 0
        assert str(pane.query_one("#meta_status_badge", Label).render()) == ""
        assert str(pane.query_one("#meta_binary_badge", Label).render()) == ""
        assert "No matching tools" in str(pane.query_one("#inspector_desc_text").render())
