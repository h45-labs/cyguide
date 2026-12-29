# Shared controls

[UI standards](README.md) · [Visual reference](../../../DESIGN.md#components)

**Q7 · Priority.** Give a view at most one prominent action. Use a short, bold verb such as Resume. Keep alternatives quieter. Separate destructive actions from the main action and name their effect, for example Delete session. A dialog names its subject, gives the consequence and keeps a safe exit visible.

**Q8 · Interaction states.** Keep control dimensions stable. Layer focus and status so a focused destructive action still communicates risk.

| State | Required treatment |
| --- | --- |
| Rest | Quiet edge or a compact one-row control. |
| Hover | Lighter outline on bordered controls. Preserve keyboard focus and selection. |
| Keyboard focus | Cyan edge on the active region and underlined action label. Keep a visible cue on borderless controls. |
| Selected | Graphite row in the active list. Inactive lists remember their place without a competing highlight. |
| Pressed or busy | Give immediate feedback. Indicate pending work in words and prevent duplicate submission. |
| Disabled | Keep the reason readable without hovering or focusing a disabled control. |

**Q9 · Availability.** Hide irrelevant actions such as Resume on an empty Home. Show a temporarily blocked action with a nearby reason and a recovery path. Loading, empty, unavailable and failed states must be distinguishable. Preserve successful data when another source fails.

## Implementation

**Q16 · Shared ownership.** Look for an existing widget or style before introducing a variant. Put recurring behaviour in [widgets](../../../cyguide/ui/widgets/) or [dialogs](../../../cyguide/ui/dialogs.py), reusable Rich labels in [presentation](../../../cyguide/ui/presentation.py), and shared colours and states in [TCSS](../../../cyguide/ui/style.css). Screens own composition, sizing and routing. Reuse the [resize handle and bindings](../../../cyguide/ui/widgets/resizer.py) for adjustable panes.

- Lists and tables reserve space for status and right-aligned metadata. Truncate long names first and make the full value reachable.
- Keep form labels visible when fields contain values. Show switch state in words. Keep validation beside the field and focus the first invalid entry on submission.
- Keep dialog actions reachable when the body scrolls. Feedback that requires action must remain available after a notification disappears.
- Use existing roles from [DESIGN.md](../../../DESIGN.md#colors). For a new role, update the visual reference, stylesheet and contrast checks together.

### Choosing a control

| Need | Implementation |
| --- | --- |
| Adjacent dialog actions | Use [ActionBar](../../../cyguide/ui/widgets/controls.py) for Left and Right between available buttons. Movement stops at the ends. Apply `action-primary`, `action-secondary` or `action-danger` and add `action-compact` for a one-row control. |
| Keyboard guidance | Pass complete key and action pairs to [ShortcutHints](../../../cyguide/ui/widgets/controls.py) in priority order. Give the control a bounded width. |
| Pane headings and lists | Use [PaneHeader and DashboardRow](../../../cyguide/ui/widgets/panes.py). Pass plain names or Rich Text and keep the count, date or status in the metadata slot. Use `PaneStatusItem` for a non-selectable row and `PaneEmptyState` for a heading with a recovery step. |
| Form errors | Pair each input with [FormErrorLabel](../../../cyguide/ui/widgets/forms.py). Collect issues in reading order, reveal the first affected tab with `focus_first_invalid` and clear the edited field’s error on change. Scrub credentials before displaying diagnostics. |
| Lesson sidebars | Use [resolve_two_pane_layout](../../../cyguide/ui/widgets/resizer.py) on resize, drag and keyboard changes. Reserve 40 columns for the lesson, account for each visible divider and keep user preferences separate from temporary widths. |

## Exceptions

Record the control, reason, scope and verification here when a shared rule cannot apply.

| Scope | Reason and verification |
| --- | --- |
| [Course reader](../../../cyguide/ui/screens/courses.py) | Left and Right change lessons even after clicking a button. Keep plain horizontal containers and verify [course navigation](../../../tests/integration/test_provider_lessons.py). |
| [Terminal output](../../../cyguide/ui/widgets/terminal_stream.py) | ANSI colours and spacing carry tool meaning. Preserve them in the stream and check output with styled and plain fixtures. Keep surrounding controls on the shared palette. |
| [Markdown and code](../../../cyguide/ui/widgets/markdown.py) | Syntax and reading themes distinguish tokens within lessons. Check rendered headings, code and contrast separately. Keep navigation and focus cues consistent with the app. |
