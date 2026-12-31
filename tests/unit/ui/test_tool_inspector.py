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
    one_line_summary: str = "Network mapper",
    description: str = "Full description fallback.",
    theory: str = "TCP/IP discovery fundamentals.",
    produces: list[str] | None = None,
    recipes: list[tuple[str, list[str]]] | None = None,
) -> SimpleNamespace:
    meta = SimpleNamespace(
        name=name,
        binary=binary,
        category=category,
        description=description,
        one_line_summary=one_line_summary,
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

    def __init__(
        self,
        installed_tools: set[str] | None = None,
        completed_by_tool: dict[str, frozenset[str]] | None = None,
    ):
        super().__init__()
        installed = installed_tools or set()
        self.registry = SimpleNamespace(
            get_tool_summary=lambda name, include_profiles=False: {
                "binary": name,
                "installed": name in installed,
            }
        )
        if completed_by_tool is not None:
            self.dashboard_service = SimpleNamespace(
                completed_recipes=lambda tool: completed_by_tool.get(tool, frozenset())
            )

    def compose(self) -> ComposeResult:
        yield ToolInspectorPane()


async def test_inspector_single_flow_layout_hugs_content_and_keeps_action_visible_on_overflow():
    """Short previews place the action bar right below the list; overflow scrolls and keeps it visible."""
    app = _InspectorHostApp(installed_tools={"nmap"})
    short_manifest = _make_manifest(
        "nmap",
        one_line_summary="Fast network port scanner.",
        recipes=[
            ("Quick Scan", ["-sV"]),
            ("Ping Sweep", ["-sn"]),
            ("OS Detection", ["-O"]),
            ("UDP Scan", ["-sU"]),
            ("Script Scan", ["-sC"]),
            ("Full TCP", ["-p-"]),
        ],
    )

    async with app.run_test(size=(48, 30)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        await pane.show_tool("nmap", short_manifest)
        await pilot.pause()

        title = pane.query_one("#inspector_title", Label)
        status = pane.query_one("#meta_status_badge", Label)
        scroll = pane.query_one("#inspector_desc_scroll", VerticalScroll)
        recipes_card = pane.query_one("#inspector_recipes_card")
        recipes_title = pane.query_one("#inspector_recipes_card_title", Label)
        action_bar = pane.query_one("#inspector_action_bar", Horizontal)
        btn = pane.query_one("#start_lesson_btn", Button)

        assert title.region.y == status.region.y
        assert title.region.x < status.region.x
        assert "Ready" in str(status.render())
        assert "6 RECIPES" == str(recipes_title.render())
        assert recipes_card.styles.border_top[0] == "solid"
        assert btn.region.height == 1
        assert str(btn.label) == "Enter  Open tool"

        # Action bar sits immediately below the scroll region (1-line margin-top), not pinned to bottom.
        assert action_bar.region.y == scroll.region.bottom + 1
        assert action_bar.region.bottom < pane.region.bottom
        assert scroll.max_scroll_y == 0

        # Overflowing list clamps scroll height and keeps action bar visible inside the pane.
        many_recipes = [(f"Recipe {i}", [f"-f{i}"]) for i in range(1, 25)]
        tall_manifest = _make_manifest("nmap", recipes=many_recipes)
        await pane.show_tool("nmap", tall_manifest)
        await pilot.pause()
        await pilot.resize_terminal(48, 17)
        await pilot.pause()

        assert scroll.max_scroll_y > 0
        assert action_bar.display
        assert btn.region.bottom <= pane.region.bottom


async def test_inspector_concise_summary_fallback_and_literal_numbered_recipes():
    """Uses one_line_summary with description fallback; omits theory, category, CLI, output, and flags."""
    app = _InspectorHostApp(installed_tools={"nuclei"})
    manifest = _make_manifest(
        "nuclei",
        category="Vulnerability [Assessment]",
        binary="nuclei-bin",
        one_line_summary="",
        description="Template-based vulnerability scanner.",
        theory="Long article that must not appear in preview.",
        produces=["vulnerability.found", "web.endpoint"],
        recipes=[("Scan [TCP]", ["-u", "[target]"]), ("TLS Audit", ["-t", "ssl"])],
    )

    async with app.run_test(size=(60, 20)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        await pane.show_tool("nuclei", manifest)
        await pilot.pause()

        desc_text = str(pane.query_one("#inspector_desc_text").render())
        assert desc_text == "Template-based vulnerability scanner."
        assert "Long article" not in desc_text

        nums = [str(lbl.render()) for lbl in pane.query(".inspector_recipe_row_num")]
        names = [str(lbl.render()) for lbl in pane.query(".inspector_recipe_row_name")]
        assert nums == ["01", "02"]
        assert names == ["Scan [TCP]", "TLS Audit"]

        # Category, CLI, output types, and flags are not rendered in the simplified preview.
        rendered_texts = [str(w.render()) for w in pane.query(Label)] + [desc_text]
        joined = "\n".join(rendered_texts)
        assert "Vulnerability [Assessment]" not in joined
        assert "CLI:" not in joined
        assert "Produces:" not in joined
        assert "[target]" not in joined


async def test_inspector_explains_missing_binary_and_no_recipes_while_allowing_learning():
    """Missing binary and no-recipe tools explain recovery and keep Enter Open tool enabled."""
    app = _InspectorHostApp(installed_tools={"ready_tool", "ready_no_recipes"})
    ready_with_recipes = _make_manifest("ready_tool", recipes=[("Scan", ["-sV"])])
    missing_with_recipes = _make_manifest(
        "missing_tool", binary="missing-bin", recipes=[("Scan", ["-sV"])]
    )
    ready_no_recipes = _make_manifest("ready_no_recipes", binary="ready-bin", recipes=[])
    missing_no_recipes = _make_manifest("missing_no_recipes", binary="absent-bin", recipes=[])

    async with app.run_test(size=(60, 20)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        status = pane.query_one("#meta_status_badge", Label)
        guidance = pane.query_one("#inspector_guidance", Label)
        btn = pane.query_one("#start_lesson_btn", Button)
        recipes_card = pane.query_one("#inspector_recipes_card")

        # 1. Installed + recipes: Ready badge, no guidance banner, 1 RECIPE.
        await pane.show_tool("ready_tool", ready_with_recipes)
        await pilot.pause()
        assert "Ready" in str(status.render())
        assert status.has_class("status_ready")
        assert not guidance.display
        assert recipes_card.display
        assert str(pane.query_one("#inspector_recipes_card_title", Label).render()) == "1 RECIPE"
        assert not btn.disabled
        assert str(btn.label) == "Enter  Open tool"

        # 2. Missing binary + recipes: Missing badge + guidance with Tool Health.
        await pane.show_tool("missing_tool", missing_with_recipes)
        await pilot.pause()
        assert "Missing" in str(status.render())
        assert status.has_class("status_missing")
        assert guidance.display
        text = str(guidance.render())
        assert "missing-bin" in text
        assert "Tool Health" in text
        assert "offline" in text.lower()
        assert recipes_card.display
        assert not btn.disabled

        # 3. Installed + no recipes: hides recipes card, explains what learner can do.
        await pane.show_tool("ready_no_recipes", ready_no_recipes)
        await pilot.pause()
        assert not recipes_card.display
        assert guidance.display
        assert "no guided recipes" in str(guidance.render()).lower()
        assert not btn.disabled
        assert str(btn.label) == "Enter  Open tool"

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


async def test_inspector_keyboard_reachability_and_scrolling():
    """Single preview scroll and action button are reachable by Tab and scrollable by keyboard."""
    app = _InspectorHostApp(installed_tools={"nmap"})
    many_recipes = [(f"Recipe {i}", [f"-flag{i}"]) for i in range(1, 25)]
    manifest = _make_manifest("nmap", recipes=many_recipes)

    async with app.run_test(size=(48, 17)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        await pane.show_tool("nmap", manifest)
        await pilot.pause()

        desc_scroll = pane.query_one("#inspector_desc_scroll", VerticalScroll)
        btn = pane.query_one("#start_lesson_btn", Button)

        desc_scroll.focus()
        await pilot.pause()
        assert app.focused is desc_scroll
        await pilot.press("pagedown")
        await pilot.pause()
        assert desc_scroll.scroll_y > 0

        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is btn


async def test_inspector_clears_stale_data_on_switch_and_empty():
    """Switching tools or entering empty state clears stale badges, recipes, and scroll offsets."""
    app = _InspectorHostApp(installed_tools={"nmap"})
    tool_a = _make_manifest(
        "nmap",
        one_line_summary="Network scanner.",
        recipes=[(f"Recipe {i}", [f"-f{i}"]) for i in range(1, 21)],
    )
    tool_b = _make_manifest(
        "gobuster",
        one_line_summary="Directory brute forcer.",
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

        # Switch to tool_b (no recipes)
        await pane.show_tool("gobuster", tool_b)
        await pilot.pause()
        assert pane.active_tool == "gobuster"
        assert len(pane.query(".inspector_recipe_row")) == 0
        assert not pane.query_one("#inspector_recipes_card").display
        assert desc_scroll.scroll_y == 0

        # Show tool_a again, then call show_empty
        await pane.show_tool("nmap", tool_a)
        await pilot.pause()
        assert len(pane.query(".inspector_recipe_row")) == 20

        await pane.show_empty("No matching tools")
        await pilot.pause()
        assert pane.active_tool is None
        assert pane.active_manifest is None
        assert not pane.query_one("#meta_status_badge").display
        assert not pane.query_one("#inspector_guidance").display
        assert not pane.query_one("#inspector_recipes_card").display
        assert not pane.query_one("#inspector_action_bar").display
        assert len(pane.query(".inspector_recipe_row")) == 0
        assert str(pane.query_one("#meta_status_badge", Label).render()) == ""
        assert "No matching tools" in str(pane.query_one("#inspector_desc_text").render())


async def test_inspector_renders_recipe_checkmarks_and_completion_count():
    """Completed recipes render a green checkmark and header count; zero completed preserves label."""
    completed = {"nmap": frozenset({"Quick Scan", "OS Detection", "Full TCP"})}
    app = _InspectorHostApp(installed_tools={"nmap"}, completed_by_tool=completed)
    manifest = _make_manifest(
        "nmap",
        recipes=[
            ("Quick Scan", ["-sV"]),
            ("Ping Sweep", ["-sn"]),
            ("OS Detection", ["-O"]),
            ("UDP Scan", ["-sU"]),
            ("Script Scan", ["-sC"]),
            ("Aggressive", ["-A"]),
            ("Full TCP", ["-p-"]),
        ],
    )

    async with app.run_test(size=(60, 24)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        await pane.show_tool("nmap", manifest)
        await pilot.pause()

        recipes_title = pane.query_one("#inspector_recipes_card_title", Label)
        assert str(recipes_title.render()) == "7 RECIPES  ·  3 complete"

        num_labels = list(pane.query(".inspector_recipe_row_num"))
        assert [str(lbl.render()) for lbl in num_labels] == [
            "✓",
            "02",
            "✓",
            "04",
            "05",
            "06",
            "✓",
        ]
        for idx in (0, 2, 6):
            rendered = num_labels[idx].render()
            assert rendered.plain == "✓"
            assert any(str(span.style) == "#34d399" for span in rendered.spans)
        for idx in (1, 3, 4, 5):
            rendered = num_labels[idx].render()
            assert rendered.plain != "✓"
            assert not rendered.spans


async def test_inspector_clears_stale_checkmarks_on_reused_rows_and_refresh():
    """Switching tools or refreshing clears stale checkmarks on reused RecipeRowItem rows."""
    completed: dict[str, frozenset[str]] = {
        "nmap": frozenset({"Quick Scan", "Ping Sweep"}),
        "gobuster": frozenset(),
    }
    app = _InspectorHostApp(installed_tools={"nmap", "gobuster"}, completed_by_tool=completed)
    nmap_manifest = _make_manifest(
        "nmap",
        recipes=[("Quick Scan", ["-sV"]), ("Ping Sweep", ["-sn"]), ("OS Detection", ["-O"])],
    )
    gobuster_manifest = _make_manifest(
        "gobuster",
        recipes=[("Dir Scan", ["dir"]), ("DNS Enum", ["dns"])],
    )

    async with app.run_test(size=(60, 24)) as pilot:
        pane = app.query_one(ToolInspectorPane)
        await pane.show_tool("nmap", nmap_manifest)
        await pilot.pause()

        assert (
            str(pane.query_one("#inspector_recipes_card_title", Label).render())
            == "3 RECIPES  ·  2 complete"
        )
        assert [str(lbl.render()) for lbl in pane.query(".inspector_recipe_row_num")] == [
            "✓",
            "✓",
            "03",
        ]

        # Switch to gobuster: reused rows 1 and 2 must clear green checkmarks and show numbers.
        await pane.show_tool("gobuster", gobuster_manifest)
        await pilot.pause()

        assert str(pane.query_one("#inspector_recipes_card_title", Label).render()) == "2 RECIPES"
        num_labels = list(pane.query(".inspector_recipe_row_num"))
        assert [str(lbl.render()) for lbl in num_labels] == ["01", "02"]
        assert all(not lbl.render().spans for lbl in num_labels)

        # Refresh same tool after completion state changes.
        completed["gobuster"] = frozenset({"Dir Scan"})
        await pane.show_tool("gobuster", gobuster_manifest)
        await pilot.pause()

        assert (
            str(pane.query_one("#inspector_recipes_card_title", Label).render())
            == "2 RECIPES  ·  1 complete"
        )
        assert [str(lbl.render()) for lbl in pane.query(".inspector_recipe_row_num")] == ["✓", "02"]

        completed["gobuster"] = frozenset()
        await pane.show_tool("gobuster", gobuster_manifest)
        await pilot.pause()

        assert str(pane.query_one("#inspector_recipes_card_title", Label).render()) == "2 RECIPES"
        assert [str(lbl.render()) for lbl in pane.query(".inspector_recipe_row_num")] == [
            "01",
            "02",
        ]
