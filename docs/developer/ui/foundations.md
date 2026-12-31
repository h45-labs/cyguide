# Foundations

[UI standards](README.md) · [Visual reference](../../../DESIGN.md)

## Purpose and guidance

**Q1 · One task.** Give the current task the most space and the next useful action the strongest emphasis. A blocking problem takes priority where it occurs. Keep counts and unrelated diagnostics secondary.

**Q2 · One identity.** Keep typography, focus treatment and colour meanings consistent. Use the [palette roles](../../../DESIGN.md#colors) to distinguish neutral muted section headings from cyan counts, solid primary actions and keyboard focus on neutral charcoal surfaces. Identify Learn or Practice in words alongside the current tool or session. Give learners room to read in Learn and preserve consecutive output lines in Power.

**Q3 · Guidance at the point of need.** Give an empty view one useful instruction. During work, show short hints for the current context. Put the full explanation in Help. Name the problem and recovery step next to the affected control. Preserve the learner’s input.

| Situation | Example |
| --- | --- |
| Empty Practice workspace | Press Ctrl+S to create a session. |
| Tool has no recipe | Read the tool overview or choose another tool. |
| Tool unavailable | This tool is missing. Check Tool Health before running it. |

Use the actual bound key and available destination. Keep the same action name in the button, shortcut hint and Help.

## Space and hierarchy

**Q4 · Allocate surplus space to the task.** Keep navigation compact and resizable. Let output grow. Keep lesson prose at a comfortable reading width, with extra space for examples. Show longer names and relevant session details on wide Home views.

**Q5 · Quiet dividers.** Outline the focused pane and dialogs. Use spacing or one divider between sections. Present Home counts in one unboxed line. Counts describe the catalogue and active personal work, so a failed source gets an unavailable label or dash with an explanation. Zero means a successful empty result. Reuse the shared left-rail CSS classes (`.surface-pane`, `.screen-header`, `.sidebar-pane`, `.search-well`) and the widget primitives in `cyguide/ui/widgets/panes.py` (`ScreenHeader`, `SidebarBrand`, `SearchWell`) so every screen shares the same rail-and-surface grammar.

**Q6 · Task-specific spacing.** Use one column of inner padding, one row per list entry and one blank row between groups of controls. Separate lesson paragraphs. Preserve native output line breaks. See the [layout targets](responsive.md) before assigning fixed widths.
